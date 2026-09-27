import pytest
import asyncio
from datetime import datetime, timezone
from backend.app.simulator.telemetry_simulator import IndustrialTelemetrySimulator
from backend.app.analytics.detector import DeterministicAnomalyDetector
from backend.app.evidence.seo_builder import SEOBuilder
from backend.app.ingestion.opc_modbus_boundary import MockModbusTCPAdapter
from backend.app.core.errors import (
    ProtocolAccessDeniedError,
    InvalidToolArgumentsError,
    ToolAuthorizationError
)
from backend.app.tools.investigation_tools import EquipmentTelemetryArgs
from backend.app.audit.audit_logger import AuditLogger
from backend.app.core.security import UserRole, verify_tool_authorization

@pytest.mark.asyncio
async def test_telemetry_simulator_and_anomaly_detector():
    sim = IndustrialTelemetrySimulator(seed=100)
    pts = sim.generate_step("PUMP-101")
    assert len(pts) == 5

    detector = DeterministicAnomalyDetector()

    # Inject anomaly regime
    sim.set_anomaly("PUMP-101", "BEARING_DEGRADATION")
    for _ in range(15):
        anom_pts = sim.generate_step("PUMP-101")

    vib_pt = next(p for p in anom_pts if p.metric_name == "vibration_rms")
    res = detector.detect_zscore_anomaly(
        equipment_id="PUMP-101",
        metric_name="vibration_rms",
        current_value=vib_pt.value,
        historical_values=[1.8, 1.85, 1.79, 1.82, 1.81]
    )
    assert res.is_anomaly is True
    assert res.severity in ["MEDIUM", "HIGH"]
    assert res.is_calibrated is False # Verified: raw z-score is not called a probability

@pytest.mark.asyncio
async def test_protocol_write_prohibition():
    adapter = MockModbusTCPAdapter()
    val = adapter.read_register(100)
    assert val > 0.0

    with pytest.raises(ProtocolAccessDeniedError):
        adapter.write_register(100, 999.0)

    with pytest.raises(ProtocolAccessDeniedError):
        adapter.set_equipment_state("PUMP-101", "STOP")

@pytest.mark.asyncio
async def test_tool_strict_argument_rejection():
    # Attempting to pass unexpected / fake tool argument must fail schema validation (extra="forbid")
    with pytest.raises(Exception):
        EquipmentTelemetryArgs(
            equipment_id="PUMP-101",
            minutes_back=30,
            unexpected_malicious_arg="injection_attempt"
        )

@pytest.mark.asyncio
async def test_rbac_authorization():
    # Operator cannot run maintenance history tool
    with pytest.raises(ToolAuthorizationError):
        verify_tool_authorization("get_maintenance_history", UserRole.OPERATOR)

    # Reliability Engineer can run maintenance history tool
    verify_tool_authorization("get_maintenance_history", UserRole.RELIABILITY_ENGINEER)

@pytest.mark.asyncio
async def test_audit_hash_calculation():
    logger = AuditLogger()
    h1 = logger.calculate_hash(
        prev_hash="0"*64,
        timestamp_str="2026-09-27T12:00:00Z",
        actor_id="usr-1",
        actor_role="OPERATOR",
        action="TEST_ACTION",
        resource="res-1",
        request_payload={"a": 1},
        result_status="SUCCESS",
        result_payload={"b": 2}
    )
    assert len(h1) == 64
