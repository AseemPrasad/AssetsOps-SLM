import asyncio
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field, ConfigDict, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.config import settings
from backend.app.core.security import UserRole, verify_tool_authorization
from backend.app.core.errors import (
    InvalidToolArgumentsError,
    ToolExecutionTimeoutError,
    DatabaseAccessError
)
from backend.app.db.models import Telemetry, Anomaly, Equipment, MaintenanceRecord

# Strict Input Schemas for Tools (extra = "forbid" ensures unexpected args are rejected, not ignored!)

class EquipmentTelemetryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)
    minutes_back: int = Field(default=60, ge=1, le=1440)
    metric_name: Optional[str] = Field(default=None, max_length=settings.MAX_ARGUMENT_LENGTH)
    max_rows: int = Field(default=50, ge=1, le=settings.MAX_RESULT_ROWS_PER_TOOL)

class AnomalyDetailsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    anomaly_id: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)

class SensorSpecsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)

class MaintenanceHistoryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)
    limit: int = Field(default=10, ge=1, le=50)

class SimilarIncidentsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)
    metric_name: str = Field(..., max_length=settings.MAX_ARGUMENT_LENGTH)
    limit: int = Field(default=5, ge=1, le=20)


class DeterministicToolRegistry:
    """Registry and executor for deterministic investigation tools."""

    @staticmethod
    async def execute_get_equipment_telemetry(
        db: AsyncSession,
        user_role: UserRole,
        args_dict: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        verify_tool_authorization("get_equipment_telemetry", user_role)
        try:
            args = EquipmentTelemetryArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'get_equipment_telemetry': {e}")

        cutoff = datetime.now(timezone.utc) - timedelta(minutes=args.minutes_back)

        stmt = select(Telemetry).where(
            Telemetry.equipment_id == args.equipment_id,
            Telemetry.timestamp >= cutoff
        )
        if args.metric_name:
            stmt = stmt.where(Telemetry.metric_name == args.metric_name)

        stmt = stmt.order_by(Telemetry.timestamp.desc()).limit(args.max_rows)

        try:
            res = await db.execute(stmt)
            records = list(res.scalars().all())
            return [
                {
                    "equipment_id": r.equipment_id,
                    "timestamp": r.timestamp.isoformat(),
                    "metric_name": r.metric_name,
                    "value": r.value,
                    "unit": r.unit
                }
                for r in records
            ]
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in get_equipment_telemetry: {e}")

    @staticmethod
    async def execute_get_anomaly_details(
        db: AsyncSession,
        user_role: UserRole,
        args_dict: Dict[str, Any]
    ) -> Dict[str, Any]:
        verify_tool_authorization("get_anomaly_details", user_role)
        try:
            args = AnomalyDetailsArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'get_anomaly_details': {e}")

        stmt = select(Anomaly).where(Anomaly.anomaly_id == args.anomaly_id)
        try:
            res = await db.execute(stmt)
            anomaly = res.scalar_one_or_none()
            if not anomaly:
                return {"error": f"Anomaly with ID '{args.anomaly_id}' not found."}
            return {
                "anomaly_id": anomaly.anomaly_id,
                "equipment_id": anomaly.equipment_id,
                "timestamp": anomaly.timestamp.isoformat(),
                "metric_name": anomaly.metric_name,
                "anomaly_score": anomaly.anomaly_score,
                "is_calibrated": anomaly.is_calibrated,
                "algorithm": anomaly.algorithm,
                "threshold": anomaly.threshold,
                "severity": anomaly.severity,
                "status": anomaly.status
            }
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in get_anomaly_details: {e}")

    @staticmethod
    async def execute_get_sensor_specs(
        db: AsyncSession,
        user_role: UserRole,
        args_dict: Dict[str, Any]
    ) -> Dict[str, Any]:
        verify_tool_authorization("get_sensor_specs", user_role)
        try:
            args = SensorSpecsArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'get_sensor_specs': {e}")

        stmt = select(Equipment).where(Equipment.equipment_id == args.equipment_id)
        try:
            res = await db.execute(stmt)
            eq = res.scalar_one_or_none()
            if not eq:
                return {"error": f"Equipment with ID '{args.equipment_id}' not found."}
            return {
                "equipment_id": eq.equipment_id,
                "name": eq.name,
                "asset_type": eq.asset_type,
                "location": eq.location,
                "specs": eq.specs,
                "status": eq.status
            }
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in get_sensor_specs: {e}")

    @staticmethod
    async def execute_get_maintenance_history(
        db: AsyncSession,
        user_role: UserRole,
        args_dict: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        verify_tool_authorization("get_maintenance_history", user_role)
        try:
            args = MaintenanceHistoryArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'get_maintenance_history': {e}")

        stmt = select(MaintenanceRecord).where(
            MaintenanceRecord.equipment_id == args.equipment_id
        ).order_by(MaintenanceRecord.timestamp.desc()).limit(args.limit)

        try:
            res = await db.execute(stmt)
            records = list(res.scalars().all())
            return [
                {
                    "equipment_id": r.equipment_id,
                    "timestamp": r.timestamp.isoformat(),
                    "action_taken": r.action_taken,
                    "technician": r.technician,
                    "notes": r.notes
                }
                for r in records
            ]
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in get_maintenance_history: {e}")

    @staticmethod
    async def execute_get_similar_past_incidents(
        db: AsyncSession,
        user_role: UserRole,
        args_dict: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        verify_tool_authorization("get_similar_past_incidents", user_role)
        try:
            args = SimilarIncidentsArgs(**args_dict)
        except Exception as e:
            raise InvalidToolArgumentsError(f"Invalid arguments for 'get_similar_past_incidents': {e}")

        stmt = select(Anomaly).where(
            Anomaly.equipment_id == args.equipment_id,
            Anomaly.metric_name == args.metric_name
        ).order_by(Anomaly.timestamp.desc()).limit(args.limit)

        try:
            res = await db.execute(stmt)
            records = list(res.scalars().all())
            return [
                {
                    "anomaly_id": r.anomaly_id,
                    "timestamp": r.timestamp.isoformat(),
                    "severity": r.severity,
                    "algorithm": r.algorithm,
                    "anomaly_score": r.anomaly_score
                }
                for r in records
            ]
        except Exception as e:
            raise DatabaseAccessError(f"Database query failed in get_similar_past_incidents: {e}")

    @classmethod
    async def dispatch_tool(
        cls,
        tool_name: str,
        tool_args: Dict[str, Any],
        db: AsyncSession,
        user_role: UserRole
    ) -> Any:
        """Dispatches tool execution with strict timeout wrapper."""
        tools_map = {
            "get_equipment_telemetry": cls.execute_get_equipment_telemetry,
            "get_anomaly_details": cls.execute_get_anomaly_details,
            "get_sensor_specs": cls.execute_get_sensor_specs,
            "get_maintenance_history": cls.execute_get_maintenance_history,
            "get_similar_past_incidents": cls.execute_get_similar_past_incidents,
        }

        func = tools_map.get(tool_name)
        if not func:
            from backend.app.core.errors import UnknownToolError
            raise UnknownToolError(f"Tool '{tool_name}' is not recognized in deterministic registry.")

        try:
            return await asyncio.wait_for(
                func(db, user_role, tool_args),
                timeout=settings.TOOL_EXECUTION_TIMEOUT_SECONDS
            )
        except asyncio.TimeoutError:
            raise ToolExecutionTimeoutError(
                f"Tool '{tool_name}' exceeded timeout budget of {settings.TOOL_EXECUTION_TIMEOUT_SECONDS}s."
            )
