import pytest
from httpx import ASGITransport, AsyncClient

from apps.edge_api.main import app


@pytest.mark.asyncio
async def test_health_endpoint_integration():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["service"] == "edge-api"
