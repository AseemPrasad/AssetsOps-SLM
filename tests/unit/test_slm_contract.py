import uuid
from datetime import datetime, timezone

import pytest

from database.connection import AsyncSessionLocal, init_db
from models.db import Asset, TelemetryPoint
from packages.auth.security import UserRole
from packages.schemas.seo import SEOBuilder, TelemetryMetricSummary
from packages.slm_runtime.contract import DiscriminatedSLMResponse, PromptInjectionSanitizer
from packages.slm_runtime.provider import MockSLMProvider
from packages.slm_runtime.tool_call_engine import ConstrainedSLMEngine


def test_discriminated_response_contract_validation():
    # Valid call_tool state
    valid_tool_call = {
        "action": "call_tool",
        "tool_name": "get_asset_history",
        "tool_args": {"asset_id": "PUMP-101", "hours": 24},
    }
    resp1 = DiscriminatedSLMResponse(**valid_tool_call)
    assert resp1.action == "call_tool"
    assert resp1.tool_name == "get_asset_history"

    # Valid respond state
    valid_respond = {"action": "respond", "text": "### OBSERVED TELEMETRY\n- PUMP-101 vibration elevated."}
    resp2 = DiscriminatedSLMResponse(**valid_respond)
    assert resp2.action == "respond"
    assert resp2.tool_name is None

    # Invalid tool_name rejection
    invalid_tool = {"action": "call_tool", "tool_name": "malicious_unregistered_tool", "tool_args": {}}
    with pytest.raises(Exception):
        DiscriminatedSLMResponse(**invalid_tool)


def test_prompt_injection_sanitizer_ungrounded_claims():
    raw_ungrounded = "The bearing has failed completely due to overload."
    sanitized = PromptInjectionSanitizer.sanitize_response(raw_ungrounded)
    assert sanitized.claims_grounded is False
    assert "[Claim flagged as ungrounded" in sanitized.sanitized_text

    raw_grounded = "Metric vibration_rms increased 31% relative to baseline mean of 1.85 mm/s."
    sanitized_good = PromptInjectionSanitizer.sanitize_response(raw_grounded)
    assert sanitized_good.claims_grounded is True


@pytest.mark.asyncio
async def test_engine_tool_call_iteration_and_fallback():
    await init_db()
    uid = uuid.uuid4().hex[:8]
    now = datetime.now(timezone.utc)

    # Seed asset
    async with AsyncSessionLocal() as session:
        ast = Asset(asset_id=f"AST-{uid}", zone_id="ZONE-BAY4", name="Test Pump", asset_type="Pump")
        tp = TelemetryPoint(
            sensor_id="SENS-01",
            asset_id=f"AST-{uid}",
            timestamp=now,
            metric_name="vibration_rms",
            value=7.42,
            unit="mm/s",
            quality="good",
        )
        session.add_all([ast, tp])
        await session.commit()

    seo = SEOBuilder.build(
        anomaly=type("Anom", (), {"anomaly_id": f"ANOM-{uid}", "equipment_id": f"AST-{uid}", "timestamp": now})(),
        equipment_info={"name": "Test Pump", "asset_type": "Pump", "location": "Zone 4", "status": "OPERATIONAL"},
        historical_telemetry=[
            {"metric_name": "vibration_rms", "value": 7.42, "unit": "mm/s"},
            {"metric_name": "vibration_rms", "value": 1.85, "unit": "mm/s"},
        ],
        candidate_rules=[],
    )

    engine = ConstrainedSLMEngine(provider=MockSLMProvider())

    async with AsyncSessionLocal() as session:
        res = await engine.run_investigation(
            user_query="Investigate vibration anomaly",
            seo=seo,
            db=session,
            user_role=UserRole.OPERATOR,
            investigation_id=f"INV-{uid}",
        )

        assert res.status in ("SUCCESS", "FALLBACK")
        assert len(res.final_response) > 0
        assert "OBSERVED TELEMETRY" in res.final_response
