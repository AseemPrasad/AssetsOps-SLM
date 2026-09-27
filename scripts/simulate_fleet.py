import asyncio
import hashlib
import json
import logging
import sys
from typing import List

from database.connection import AsyncSessionLocal, init_db
from models.db import Deployment, DeploymentTarget, EdgeGateway, ModelManifest, Plant, Rollout, utc_now
from packages.control_plane.identity import IdentityVerificationProvider
from packages.control_plane.staged_rollout import StagedRolloutEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("assetops.fleet_simulator")


async def run_fleet_simulation():
    """
    Fleet Management Simulation Script.
    Simulates:
    1. Zero-Touch Provisioning (ZTP) of Gateways across multiple plants.
    2. Heartbeat telemetry ingestion.
    3. Staged Rollout (Canary phase -> Safety threshold check -> Automatic Pause/Rollback).
    """
    logger.info("Initializing database connection for Fleet Simulation...")
    await init_db()

    async with AsyncSessionLocal() as session:
        # Seed Plants
        plants = ["PLANT-BAY-01", "PLANT-BAY-02", "PLANT-STEEL-03"]
        from sqlalchemy import select
        for p_id in plants:
            res = await session.execute(select(Plant).where(Plant.plant_id == p_id))
            if not res.scalar_one_or_none():
                p = Plant(plant_id=p_id, name=f"Industrial Facility {p_id}", location="Region-East")
                session.add(p)
        await session.commit()

        # 1. Register fleet gateways (Simulating 15 gateways across 3 plants)
        identity_provider = IdentityVerificationProvider(dev_mode=True)
        gateways: List[EdgeGateway] = []

        logger.info("Simulating Zero-Touch Provisioning (ZTP) gateway registration...")
        for i in range(1, 16):
            plant_id = plants[(i - 1) % len(plants)]
            gw_id = f"GW-{plant_id[:5]}-{i:03d}"

            identity = identity_provider.verify_client_certificate(gateway_id=gw_id)
            gw = EdgeGateway(
                gateway_id=gw_id,
                plant_id=plant_id,
                plant_zone=f"ZONE-SEC-{(i % 4) + 1}",
                hostname=f"edge-pc-{i:03d}.internal",
                firmware_version="2.1.0",
                app_version="1.0.0",
                model_version="1.0.0",
                cert_fingerprint=identity.cert_fingerprint,
                status="ONLINE",
            )
            session.add(gw)
            gateways.append(gw)

        await session.commit()
        logger.info(f"Successfully registered {len(gateways)} gateways across {len(plants)} plants.")

        # 2. Seed active Model Manifest & Deployment
        manifest = ModelManifest(
            model_id="MOD-QWEN-2.5-CODER-V2",
            name="Qwen 2.5 Coder 7B Industrial V2",
            version="2.0.0",
            provider="ollama",
            runtime="ollama",
            architecture="Qwen2.5-Coder",
            quantization="Q4_K_M",
            checksum="a1b2c3d4e5f678901234567890abcdef1234567890abcdef1234567890abcdef",
            artifact_url="http://control-plane.internal/models/qwen2.5-v2.bin",
            config_hash="cfg_hash_v2",
            active=True,
        )
        session.add(manifest)
        await session.commit()

        deployment_id = "DEP-RELEASE-2026.1"
        deployment = Deployment(
            deployment_id=deployment_id,
            manifest_id=manifest.model_id,
            target_plant_ids={"plants": plants},
            status="IN_PROGRESS",
        )
        session.add(deployment)

        # Seed deployment targets
        for gw in gateways:
            target = DeploymentTarget(
                target_id=f"TGT-{gw.gateway_id}",
                deployment_id=deployment_id,
                gateway_id=gw.gateway_id,
                plant_id=gw.plant_id,
                status="PENDING",
            )
            session.add(target)

        await session.commit()

        # 3. Create Staged Rollout with Canary Plant
        rollout_engine = StagedRolloutEngine()
        rollout = await rollout_engine.create_rollout(
            db=session,
            deployment_id=deployment_id,
            name="Qwen 2.5 Coder Fleet Rollout v2.0",
            canary_plant_id="PLANT-BAY-01",
            canary_ratio=0.33,
            safety_thresholds={
                "max_inference_latency_ms": 4000.0,
                "max_fallback_rate": 0.05,
                "max_tool_error_rate": 0.02,
            },
        )
        logger.info(f"Created rollout '{rollout.rollout_id}' with state '{rollout.state}'. Initiating Canary Phase...")

        rollout = await rollout_engine.start_canary_phase(session, rollout.rollout_id)
        logger.info(f"Rollout state updated to '{rollout.state}'. Target Canary Plant: {rollout.canary_plant_id}")

        # 4. Simulate Heartbeats with High Latency Anomaly on Canary Gateway to trigger Safety Gate
        from models.db import GatewayHeartbeat
        for gw in gateways:
            # Simulate normal heartbeats for non-canary, but spike latency on canary gateways to test automatic safety pause
            latency = 1200.0
            fallback_rate = 0.01
            tool_error_rate = 0.00

            if gw.plant_id == "PLANT-BAY-01":
                # Canary plant failure scenario
                latency = 6500.0  # Exceeds max 4000ms threshold!
                fallback_rate = 0.12  # Exceeds max 0.05 threshold!

            hb = GatewayHeartbeat(
                heartbeat_id=f"HB-SIM-{gw.gateway_id}",
                gateway_id=gw.gateway_id,
                cpu_percent=45.0,
                ram_percent=60.0,
                disk_percent=30.0,
                temperature_c=42.5,
                app_version="1.0.0",
                model_version="2.0.0" if gw.plant_id == "PLANT-BAY-01" else "1.0.0",
                inference_latency_ms=latency,
                fallback_rate=fallback_rate,
                tool_error_rate=tool_error_rate,
                health_state="DEGRADED" if latency > 4000 else "HEALTHY",
            )
            session.add(hb)

        await session.commit()

        # 5. Evaluate Rollout Safety Gates
        logger.info("Evaluating rollout safety gates against fleet heartbeats...")
        eval_res = await rollout_engine.evaluate_rollout_gates(session, rollout.rollout_id)
        logger.info(f"Rollout Evaluation Result: {json.dumps(eval_res, indent=2)}")

        if eval_res["state"] == "PAUSED":
            logger.warning("Safety gate violated! Rollout automatically PAUSED.")
            logger.info("Executing automatic rollback command...")
            rb_res = await rollout_engine.trigger_rollback(session, rollout.rollout_id, reason="Automatic safety gate pause")
            logger.info(f"Rollback Complete. Final Rollout State: '{rb_res.state}'")

    logger.info("Fleet simulation finished successfully.")


if __name__ == "__main__":
    asyncio.run(run_fleet_simulation())
