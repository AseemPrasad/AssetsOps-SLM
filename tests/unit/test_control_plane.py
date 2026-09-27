import pytest
from httpx import ASGITransport, AsyncClient

from apps.edge_api.main import app
from database.connection import AsyncSessionLocal, init_db
from models.db import ConfigurationVersion, Deployment, EdgeGateway, ModelManifest, Plant, Rollout
from packages.control_plane.identity import IdentityVerificationProvider
from packages.control_plane.staged_rollout import StagedRolloutEngine


@pytest.mark.asyncio
async def test_identity_verification_provider():
    provider = IdentityVerificationProvider(dev_mode=True)
    identity_dev = provider.verify_client_certificate(gateway_id="GW-TEST-001")
    assert identity_dev.is_valid
    assert identity_dev.auth_mode == "DEV_SELF_SIGNED"

    identity_mtls = provider.verify_client_certificate(gateway_id="GW-TEST-002", cert_pem="-----BEGIN CERTIFICATE-----\nMOCK\n-----END CERTIFICATE-----")
    assert identity_mtls.is_valid
    assert identity_mtls.auth_mode == "ENTERPRISE_MTLS"


@pytest.mark.asyncio
async def test_control_plane_endpoints():
    await init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # 1. Register Gateway
        reg_payload = {
            "gateway_id": "GW-PLANT1-001",
            "plant_id": "PLANT-01",
            "plant_zone": "ZONE-BAY1",
            "hostname": "edge-gw-01.internal",
            "firmware_version": "2.0.0",
        }
        res_reg = await client.post("/control-plane/register", json=reg_payload)
        assert res_reg.status_code == 200
        data_reg = res_reg.json()
        assert data_reg["gateway_id"] == "GW-PLANT1-001"
        assert data_reg["status"] == "ONLINE"

        # 2. Gateway Heartbeat
        hb_payload = {
            "gateway_id": "GW-PLANT1-001",
            "cpu_percent": 34.5,
            "ram_percent": 55.0,
            "disk_percent": 22.0,
            "temperature_c": 41.2,
            "inference_latency_ms": 1100.0,
            "fallback_rate": 0.0,
            "tool_error_rate": 0.0,
            "health_state": "HEALTHY",
        }
        res_hb = await client.post("/control-plane/heartbeat", json=hb_payload)
        assert res_hb.status_code == 200
        assert res_hb.json()["status"] == "ACK"

        # 3. Get Gateway Config
        res_cfg = await client.get("/control-plane/config?gateway_id=GW-PLANT1-001")
        assert res_cfg.status_code == 200
        data_cfg = res_cfg.json()
        assert data_cfg["gateway_id"] == "GW-PLANT1-001"
        assert "configuration" in data_cfg

        # 4. Get Model Manifest
        res_man = await client.get("/control-plane/model-manifest?gateway_id=GW-PLANT1-001")
        assert res_man.status_code == 200
        data_man = res_man.json()
        assert data_man["gateway_id"] == "GW-PLANT1-001"
        assert "checksum" in data_man
        assert "artifact_url" in data_man

        # 5. Report Deployment Status
        status_payload = {
            "gateway_id": "GW-PLANT1-001",
            "deployment_id": "DEP-TEST-01",
            "status": "HEALTHY",
        }
        res_dep = await client.post("/control-plane/deployment-status", json=status_payload)
        assert res_dep.status_code == 200
        assert res_dep.json()["deployment_status"] == "HEALTHY"


@pytest.mark.asyncio
async def test_staged_rollout_engine_canary_and_rollback():
    await init_db()
    async with AsyncSessionLocal() as session:
        import uuid
        deployment_id = f"DEP-ROLLOUT-{uuid.uuid4().hex[:6].upper()}"
        deployment = Deployment(
            deployment_id=deployment_id,
            manifest_id="MOD-001",
            target_plant_ids={"plants": ["PLANT-01"]},
            status="IN_PROGRESS",
        )
        session.add(deployment)
        await session.commit()

        # Create Rollout
        engine = StagedRolloutEngine()
        rollout = await engine.create_rollout(
            db=session,
            deployment_id=deployment_id,
            name="Test Canary Rollout",
            canary_plant_id="PLANT-01",
            canary_ratio=0.5,
        )
        assert rollout.state == "PENDING"

        # Start Canary
        rollout = await engine.start_canary_phase(session, rollout.rollout_id)
        assert rollout.state == "CANARY"

        # Promote to Expanding
        rollout = await engine.promote_expanding(session, rollout.rollout_id)
        assert rollout.state == "EXPANDING"

        # Trigger Rollback
        rollout = await engine.trigger_rollback(session, rollout.rollout_id, reason="Test trigger rollback")
        assert rollout.state == "ROLLED_BACK"
        assert rollout.error_reason == "Test trigger rollback"
