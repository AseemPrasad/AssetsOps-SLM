from typing import Dict, List, Optional
import pytest
from httpx import ASGITransport, AsyncClient

from apps.edge_api.main import app
from database.connection import AsyncSessionLocal, init_db
from models.db import Asset, TelemetryPoint
from packages.slm_runtime.provider import BaseSLMProvider, get_slm_provider


from database.connection import init_db
from database.seeds.seed import run_seed


class FailingSLMProvider(BaseSLMProvider):
    """Test double for unavailable or failing SLM provider."""

    async def health_check(self) -> Dict[str, Any]:
        return {"status": "UNHEALTHY", "error": "Model connection refused."}

    async def generate(self, prompt: str, system_prompt: str) -> str:
        raise RuntimeError("Model offline")


@pytest.mark.asyncio
async def test_normal_investigation_query_e2e():
    await init_db()
    await run_seed()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        req_payload = {"asset_id": "PUMP-101", "query_text": "Check vibration anomaly for PUMP-101"}
        res = await ac.post("/api/v1/investigate", json=req_payload)

    assert res.status_code == 200
    data = res.json()
    assert "investigation_id" in data
    assert "request_id" in data
    assert "correlation_id" in data
    assert data["fallback"] in (True, False)
    assert len(data["response"]) > 0
    assert "OBSERVED TELEMETRY" in data["response"]


@pytest.mark.asyncio
async def test_unauthorized_nonexistent_asset_investigation():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        req_payload = {"asset_id": "NON-EXISTENT-ASSET-999", "query_text": "Investigate asset"}
        res = await ac.post("/api/v1/investigate", json=req_payload)

    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_model_unavailable_fallback_no_http_500():
    await init_db()
    await run_seed()
    # Model unavailable should return 200 with deterministic fallback evidence, NOT HTTP 500
    from apps.edge_api.routers.investigate import router
    from packages.slm_runtime import provider as prov_mod

    original_func = prov_mod.get_slm_provider
    prov_mod.get_slm_provider = lambda config=None: FailingSLMProvider()

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            req_payload = {"asset_id": "PUMP-101", "query_text": "Investigate while model is offline"}
            res = await ac.post("/api/v1/investigate", json=req_payload)

        assert res.status_code == 200
        data = res.json()
        assert data["fallback"] is True
        assert "OBSERVED TELEMETRY" in data["response"]
        assert "FAIL-CLOSED NOTICE" in data["response"]
    finally:
        prov_mod.get_slm_provider = original_func
