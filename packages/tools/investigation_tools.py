import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db import Asset, AssetBaseline, MaintenanceRecord, TelemetryPoint
from packages.audit.audit_logger import AuditLogger
from packages.auth.security import UserRole, verify_tool_authorization
from packages.config import (
    DatabaseAccessError,
    InvalidToolArgumentsError,
    ToolExecutionTimeoutError,
    UnknownToolError,
    settings,
)

logger = logging.getLogger("assetops.tools")
audit_logger = AuditLogger()


# ---------------------------------------------------------------------------
# Strict Input Pydantic Argument Schemas (No arbitrary extra fields allowed)
# ---------------------------------------------------------------------------
class GetAssetHistoryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str = Field(..., min_length=3, max_length=settings.MAX_ARGUMENT_LENGTH, pattern=r"^[a-zA-Z0-9_-]+$")
    hours: int = Field(default=24, ge=1, le=168, description="Bounded history window in hours (1-168)")
    metric_name: Optional[str] = Field(default=None, max_length=settings.MAX_ARGUMENT_LENGTH)
    max_rows: int = Field(default=50, ge=1, le=settings.MAX_RESULT_ROWS_PER_TOOL)


class QueryCMMSMaintenanceLogsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str = Field(..., min_length=3, max_length=settings.MAX_ARGUMENT_LENGTH, pattern=r"^[a-zA-Z0-9_-]+$")
    limit: int = Field(default=10, ge=1, le=50, description="Bounded result row limit (1-50)")


class CompareBaselineMetricsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str = Field(..., min_length=3, max_length=settings.MAX_ARGUMENT_LENGTH, pattern=r"^[a-zA-Z0-9_-]+$")
    metric_name: str = Field(..., min_length=1, max_length=settings.MAX_ARGUMENT_LENGTH)


class ListCorrelatedAssetsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plant_zone: str = Field(..., min_length=3, max_length=settings.MAX_ARGUMENT_LENGTH, pattern=r"^[a-zA-Z0-9_-]+$")
    time_window_minutes: int = Field(default=60, ge=1, le=1440, description="Correlation window in minutes (1-1440)")
    max_rows: int = Field(default=20, ge=1, le=50)


# Backward compatibility argument models
class AnomalyDetailsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    anomaly_id: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)


class SensorSpecsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    equipment_id: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)


class SimilarIncidentsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    equipment_id: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)
    metric_name: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)
    limit: int = Field(default=5, ge=1, le=20)


# ---------------------------------------------------------------------------
# Deterministic Tool Execution Registry
# ---------------------------------------------------------------------------
class DeterministicToolRegistry:
    """
    Deterministic Tool Execution Layer for SLM Investigation Workflows.
    Enforces strict Pydantic argument validation, RBAC authorization,
    parameterized database queries, result bounds, timeouts, and audit logging.
    """

    # 1. get_asset_history(asset_id, hours)
    @staticmethod
    async def execute_get_asset_history(
        db: AsyncSession, user_role: UserRole, args_dict: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        verify_tool_authorization("get_asset_history", user_role)
        try:
            args = GetAssetHistoryArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'get_asset_history': {e}")

        cutoff = datetime.now(timezone.utc) - timedelta(hours=args.hours)

        stmt = select(TelemetryPoint).where(
            TelemetryPoint.asset_id == args.asset_id, TelemetryPoint.timestamp >= cutoff
        )
        if args.metric_name:
            stmt = stmt.where(TelemetryPoint.metric_name == args.metric_name)

        stmt = stmt.order_by(TelemetryPoint.timestamp.desc()).limit(args.max_rows)

        try:
            res = await db.execute(stmt)
            records = list(res.scalars().all())
            return [
                {
                    "asset_id": r.asset_id,
                    "sensor_id": r.sensor_id,
                    "timestamp": r.timestamp.isoformat(),
                    "metric_name": r.metric_name,
                    "value": r.value,
                    "unit": r.unit,
                    "quality": r.quality,
                }
                for r in records
            ]
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in get_asset_history: {e}")

    # 2. query_cmms_maintenance_logs(asset_id, limit)
    @staticmethod
    async def execute_query_cmms_maintenance_logs(
        db: AsyncSession, user_role: UserRole, args_dict: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        verify_tool_authorization("query_cmms_maintenance_logs", user_role)
        try:
            args = QueryCMMSMaintenanceLogsArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'query_cmms_maintenance_logs': {e}")

        stmt = (
            select(MaintenanceRecord)
            .where(MaintenanceRecord.equipment_id == args.asset_id)
            .order_by(MaintenanceRecord.timestamp.desc())
            .limit(args.limit)
        )

        try:
            res = await db.execute(stmt)
            records = list(res.scalars().all())
            return [
                {
                    "equipment_id": r.equipment_id,
                    "timestamp": r.timestamp.isoformat(),
                    "action_taken": r.action_taken,
                    "technician": r.technician,
                    "notes": r.notes,
                }
                for r in records
            ]
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in query_cmms_maintenance_logs: {e}")

    # 3. compare_baseline_metrics(asset_id, metric_name)
    @staticmethod
    async def execute_compare_baseline_metrics(
        db: AsyncSession, user_role: UserRole, args_dict: Dict[str, Any]
    ) -> Dict[str, Any]:
        verify_tool_authorization("compare_baseline_metrics", user_role)
        try:
            args = CompareBaselineMetricsArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'compare_baseline_metrics': {e}")

        # Fetch baseline record
        stmt_base = select(AssetBaseline).where(
            AssetBaseline.asset_id == args.asset_id, AssetBaseline.metric_name == args.metric_name
        )
        # Fetch latest telemetry reading
        stmt_latest = (
            select(TelemetryPoint)
            .where(TelemetryPoint.asset_id == args.asset_id, TelemetryPoint.metric_name == args.metric_name)
            .order_by(TelemetryPoint.timestamp.desc())
            .limit(1)
        )

        try:
            res_base = await db.execute(stmt_base)
            baseline = res_base.scalar_one_or_none()

            res_latest = await db.execute(stmt_latest)
            latest = res_latest.scalar_one_or_none()

            if not baseline:
                return {"error": f"No baseline record found for asset '{args.asset_id}', metric '{args.metric_name}'."}

            latest_val = latest.value if latest else 0.0
            latest_ts = latest.timestamp.isoformat() if latest else None

            delta_abs = round(abs(latest_val - baseline.baseline_mean), 4)
            delta_pct = round((delta_abs / (baseline.baseline_mean if baseline.baseline_mean != 0 else 1.0)) * 100.0, 2)
            z_score = round(delta_abs / (baseline.baseline_std if baseline.baseline_std > 1e-6 else 1e-6), 4)

            return {
                "asset_id": args.asset_id,
                "metric_name": args.metric_name,
                "current_value": latest_val,
                "latest_timestamp": latest_ts,
                "baseline_mean": baseline.baseline_mean,
                "baseline_std": baseline.baseline_std,
                "min_expected": baseline.min_expected,
                "max_expected": baseline.max_expected,
                "delta_absolute": delta_abs,
                "delta_percent": delta_pct,
                "z_score": z_score,
                "is_out_of_bounds": latest_val < baseline.min_expected or latest_val > baseline.max_expected,
            }
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in compare_baseline_metrics: {e}")

    # 4. list_correlated_assets(plant_zone, time_window)
    @staticmethod
    async def execute_list_correlated_assets(
        db: AsyncSession, user_role: UserRole, args_dict: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        verify_tool_authorization("list_correlated_assets", user_role)
        try:
            args = ListCorrelatedAssetsArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'list_correlated_assets': {e}")

        stmt = select(Asset).where(Asset.zone_id == args.plant_zone).order_by(Asset.created_at.desc() if hasattr(Asset, "created_at") else Asset.asset_id.desc()).limit(args.max_rows)

        try:
            res = await db.execute(stmt)
            assets = list(res.scalars().all())
            return [
                {
                    "asset_id": a.asset_id,
                    "zone_id": a.zone_id,
                    "name": a.name,
                    "asset_type": a.asset_type,
                    "status": a.status,
                }
                for a in assets
            ]
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in list_correlated_assets: {e}")

    # Dispatcher Pipeline with strict authorization, validation, timeout, and audit logging
    @classmethod
    async def dispatch_tool(
        cls,
        tool_name: str,
        tool_args: Dict[str, Any],
        db: AsyncSession,
        user_role: UserRole,
        actor_id: str = "SLM_AGENT",
    ) -> Any:
        tools_map = {
            "get_asset_history": cls.execute_get_asset_history,
            "query_cmms_maintenance_logs": cls.execute_query_cmms_maintenance_logs,
            "compare_baseline_metrics": cls.execute_compare_baseline_metrics,
            "list_correlated_assets": cls.execute_list_correlated_assets,
            # Aliases for backward compatibility
            "get_equipment_telemetry": cls.execute_get_asset_history,
            "get_maintenance_history": cls.execute_query_cmms_maintenance_logs,
        }

        func = tools_map.get(tool_name)
        if not func:
            raise UnknownToolError(f"Tool '{tool_name}' is not recognized in deterministic registry.")

        result_status = "SUCCESS"
        result_payload: Any = {}

        try:
            result_payload = await asyncio.wait_for(
                func(db, user_role, tool_args), timeout=settings.TOOL_EXECUTION_TIMEOUT_SECONDS
            )
            return result_payload
        except asyncio.TimeoutError:
            result_status = "TIMEOUT"
            result_payload = {"error": f"Tool '{tool_name}' exceeded timeout budget."}
            raise ToolExecutionTimeoutError(f"Tool '{tool_name}' exceeded timeout budget.")
        except Exception as exc:
            result_status = "FAILED"
            result_payload = {"error": str(exc)}
            raise exc
        finally:
            # Audit hook execution
            try:
                await audit_logger.log_event(
                    db=db,
                    actor_id=actor_id,
                    actor_role=user_role.value,
                    action=f"EXECUTE_TOOL:{tool_name}",
                    resource=tool_args.get("asset_id") or tool_args.get("equipment_id") or "SYSTEM",
                    request_payload=tool_args,
                    result_status=result_status,
                    result_payload=result_payload
                    if isinstance(result_payload, dict)
                    else {"count": len(result_payload)},
                )
            except Exception as audit_err:
                logger.error(f"Audit log recording failed for tool execution '{tool_name}': {audit_err}")
