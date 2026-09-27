import uuid
from datetime import datetime, timezone

import pytest

from database.connection import AsyncSessionLocal, init_db
from models.db import Asset, AssetBaseline, MaintenanceRecord, TelemetryPoint
from packages.auth.security import UserRole
from packages.config import InvalidToolArgumentsError, ToolAuthorizationError, UnknownToolError
from packages.tools.investigation_tools import (
    CompareBaselineMetricsArgs,
    DeterministicToolRegistry,
    GetAssetHistoryArgs,
    ListCorrelatedAssetsArgs,
    QueryCMMSMaintenanceLogsArgs,
)


def test_tool_pydantic_extra_arg_rejection():
    # Extra arguments must be strictly rejected (extra='forbid')
    with pytest.raises(Exception):
        GetAssetHistoryArgs(asset_id="PUMP-101", hours=12, malicious_sql="DROP TABLE users;")

    with pytest.raises(Exception):
        QueryCMMSMaintenanceLogsArgs(asset_id="PUMP-101", limit=10, unknown_flag=True)

    with pytest.raises(Exception):
        CompareBaselineMetricsArgs(asset_id="PUMP-101", metric_name="vibration_rms", extra_val=123)

    with pytest.raises(Exception):
        ListCorrelatedAssetsArgs(plant_zone="ZONE-BAY4", unexpected_param="bad")


def test_tool_bounded_argument_constraints():
    # Hours must be between 1 and 168
    with pytest.raises(Exception):
        GetAssetHistoryArgs(asset_id="PUMP-101", hours=500)

    # CMMS Limit must be between 1 and 50
    with pytest.raises(Exception):
        QueryCMMSMaintenanceLogsArgs(asset_id="PUMP-101", limit=100)


@pytest.mark.asyncio
async def test_deterministic_tools_execution():
    await init_db()
    uid = uuid.uuid4().hex[:8]

    # Seed data
    async with AsyncSessionLocal() as session:
        ast = Asset(asset_id=f"AST-{uid}", zone_id="ZONE-BAY4", name="Test Pump", asset_type="Pump")
        tp = TelemetryPoint(
            sensor_id="SENS-01",
            asset_id=f"AST-{uid}",
            timestamp=datetime.now(timezone.utc),
            metric_name="vibration_rms",
            value=2.45,
            unit="mm/s",
            quality="good",
        )
        base = AssetBaseline(
            baseline_id=f"BASE-{uid}",
            asset_id=f"AST-{uid}",
            metric_name="vibration_rms",
            baseline_mean=1.80,
            baseline_std=0.10,
            min_expected=1.0,
            max_expected=3.0,
        )
        maint = MaintenanceRecord(
            equipment_id=f"AST-{uid}",
            timestamp=datetime.now(timezone.utc),
            action_taken="Replaced mechanical seal",
            technician="Tech_A",
        )
        session.add_all([ast, tp, base, maint])
        await session.commit()

    async with AsyncSessionLocal() as session:
        # 1. get_asset_history
        res1 = await DeterministicToolRegistry.dispatch_tool(
            "get_asset_history", {"asset_id": f"AST-{uid}", "hours": 24}, session, UserRole.OPERATOR
        )
        assert len(res1) == 1
        assert res1[0]["value"] == 2.45

        # 2. query_cmms_maintenance_logs
        res2 = await DeterministicToolRegistry.dispatch_tool(
            "query_cmms_maintenance_logs",
            {"asset_id": f"AST-{uid}", "limit": 5},
            session,
            UserRole.RELIABILITY_ENGINEER,
        )
        assert len(res2) == 1
        assert res2[0]["action_taken"] == "Replaced mechanical seal"

        # 3. compare_baseline_metrics
        res3 = await DeterministicToolRegistry.dispatch_tool(
            "compare_baseline_metrics",
            {"asset_id": f"AST-{uid}", "metric_name": "vibration_rms"},
            session,
            UserRole.OPERATOR,
        )
        assert res3["baseline_mean"] == 1.80
        assert res3["current_value"] == 2.45

        # 4. list_correlated_assets (Requires ENGINEER or ADMIN)
        res4 = await DeterministicToolRegistry.dispatch_tool(
            "list_correlated_assets", {"plant_zone": "ZONE-BAY4"}, session, UserRole.ENGINEER
        )
        assert any(a["asset_id"] == f"AST-{uid}" for a in res4)


@pytest.mark.asyncio
async def test_tool_rbac_authorization_rejection():
    await init_db()
    async with AsyncSessionLocal() as session:
        # TECHNICIAN role is forbidden from querying CMMS maintenance logs
        with pytest.raises(ToolAuthorizationError):
            await DeterministicToolRegistry.dispatch_tool(
                "query_cmms_maintenance_logs", {"asset_id": "PUMP-101"}, session, UserRole.TECHNICIAN
            )


@pytest.mark.asyncio
async def test_unknown_tool_and_sql_injection_attempt():
    await init_db()
    async with AsyncSessionLocal() as session:
        # Unknown tool
        with pytest.raises(UnknownToolError):
            await DeterministicToolRegistry.dispatch_tool("unknown_tool", {}, session, UserRole.ADMIN)

        # SQL Injection in asset_id should fail Pydantic pattern validation
        with pytest.raises(InvalidToolArgumentsError):
            await DeterministicToolRegistry.dispatch_tool(
                "get_asset_history", {"asset_id": "PUMP-101; DROP TABLE users; --"}, session, UserRole.OPERATOR
            )
