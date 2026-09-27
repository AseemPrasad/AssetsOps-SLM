import hashlib
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.connection import get_db
from models.db import (
    ConfigurationVersion,
    Deployment,
    DeploymentTarget,
    EdgeGateway,
    GatewayHeartbeat,
    ModelManifest,
    Plant,
    Rollout,
    RolloutEvent,
    utc_now,
)
from packages.control_plane.identity import IdentityVerificationProvider
from packages.control_plane.staged_rollout import StagedRolloutEngine

router = APIRouter(tags=["control-plane"])
identity_provider = IdentityVerificationProvider(dev_mode=True)
rollout_engine = StagedRolloutEngine()


# --- Pydantic Schemas ---
class GatewayRegisterRequest(BaseModel):
    gateway_id: str
    plant_id: str = "PLANT-01"
    plant_zone: str = "ZONE-BAY1"
    hostname: str
    firmware_version: str = "1.0.0"
    app_version: str = "1.0.0"
    model_version: str = "1.0.0"
    cert_pem: Optional[str] = None
    provided_fingerprint: Optional[str] = None


class GatewayRegisterResponse(BaseModel):
    gateway_id: str
    status: str
    auth_mode: str
    cert_fingerprint: str
    message: str


class GatewayHeartbeatRequest(BaseModel):
    gateway_id: str
    cpu_percent: float = Field(..., ge=0.0, le=100.0)
    ram_percent: float = Field(..., ge=0.0, le=100.0)
    disk_percent: float = Field(..., ge=0.0, le=100.0)
    temperature_c: Optional[float] = None
    app_version: str = "1.0.0"
    model_version: str = "1.0.0"
    inference_latency_ms: float = 0.0
    fallback_rate: float = 0.0
    tool_error_rate: float = 0.0
    health_state: str = "HEALTHY"
    metrics_json: Dict[str, Any] = Field(default_factory=dict)


class DeploymentStatusReport(BaseModel):
    gateway_id: str
    deployment_id: str
    status: str  # INSTALLED | HEALTHY | CHECKSUM_FAILED | HEALTH_TEST_FAILED | ROLLED_BACK
    error_message: Optional[str] = None


class CreateRolloutRequest(BaseModel):
    deployment_id: str
    name: str
    canary_plant_id: str
    canary_ratio: float = 0.1
    safety_thresholds: Optional[Dict[str, Any]] = None


# --- Endpoints ---

@router.post("/control-plane/register", response_model=GatewayRegisterResponse)
async def register_gateway(req: GatewayRegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    ZTP Gateway Registration endpoint with identity verification.
    """
    identity = identity_provider.verify_client_certificate(
        gateway_id=req.gateway_id,
        cert_pem=req.cert_pem,
        provided_fingerprint=req.provided_fingerprint,
    )

    stmt = select(EdgeGateway).where(EdgeGateway.gateway_id == req.gateway_id)
    res = await db.execute(stmt)
    gw = res.scalar_one_or_none()

    if gw:
        gw.plant_id = req.plant_id
        gw.plant_zone = req.plant_zone
        gw.hostname = req.hostname
        gw.firmware_version = req.firmware_version
        gw.app_version = req.app_version
        gw.model_version = req.model_version
        gw.cert_fingerprint = identity.cert_fingerprint
        gw.last_heartbeat = utc_now()
        gw.status = "ONLINE"
    else:
        gw = EdgeGateway(
            gateway_id=req.gateway_id,
            plant_id=req.plant_id,
            plant_zone=req.plant_zone,
            hostname=req.hostname,
            firmware_version=req.firmware_version,
            app_version=req.app_version,
            model_version=req.model_version,
            cert_fingerprint=identity.cert_fingerprint,
            status="ONLINE",
        )
        db.add(gw)

    await db.commit()
    await db.refresh(gw)

    return GatewayRegisterResponse(
        gateway_id=gw.gateway_id,
        status=gw.status,
        auth_mode=identity.auth_mode,
        cert_fingerprint=identity.cert_fingerprint,
        message="Gateway identity verified and registered successfully.",
    )


@router.post("/control-plane/heartbeat")
async def process_heartbeat(req: GatewayHeartbeatRequest, db: AsyncSession = Depends(get_db)):
    """
    Ingests gateway operational telemetry (CPU, RAM, disk, temp, latency, health state).
    """
    stmt = select(EdgeGateway).where(EdgeGateway.gateway_id == req.gateway_id)
    res = await db.execute(stmt)
    gw = res.scalar_one_or_none()

    if not gw:
        raise HTTPException(status_code=404, detail=f"Gateway '{req.gateway_id}' not registered.")

    gw.last_heartbeat = utc_now()
    gw.status = "ONLINE" if req.health_state == "HEALTHY" else "DEGRADED"
    gw.app_version = req.app_version
    gw.model_version = req.model_version

    hb = GatewayHeartbeat(
        heartbeat_id=f"HB-{uuid.uuid4().hex[:12].upper()}",
        gateway_id=req.gateway_id,
        timestamp=utc_now(),
        cpu_percent=req.cpu_percent,
        ram_percent=req.ram_percent,
        disk_percent=req.disk_percent,
        temperature_c=req.temperature_c,
        app_version=req.app_version,
        model_version=req.model_version,
        inference_latency_ms=req.inference_latency_ms,
        fallback_rate=req.fallback_rate,
        tool_error_rate=req.tool_error_rate,
        health_state=req.health_state,
        metrics_json=req.metrics_json,
    )
    db.add(hb)

    await db.commit()
    return {"status": "ACK", "heartbeat_id": hb.heartbeat_id, "gateway_id": req.gateway_id}


@router.get("/control-plane/config")
async def get_gateway_config(gateway_id: str, db: AsyncSession = Depends(get_db)):
    """
    Returns active versioned configuration for a gateway.
    """
    stmt = select(ConfigurationVersion).where(ConfigurationVersion.active == True).order_by(ConfigurationVersion.created_at.desc()).limit(1)
    res = await db.execute(stmt)
    cfg = res.scalar_one_or_none()

    if not cfg:
        # Default config
        default_payload = {"log_level": "INFO", "ingestion_interval_sec": 1, "anomaly_threshold": 0.85}
        payload_hash = hashlib.sha256(str(default_payload).encode("utf-8")).hexdigest()
        cfg = ConfigurationVersion(
            config_id="CFG-DEFAULT-1.0.0",
            version="1.0.0",
            payload=default_payload,
            checksum=payload_hash,
            active=True,
        )
        db.add(cfg)
        await db.commit()

    return {
        "gateway_id": gateway_id,
        "config_id": cfg.config_id,
        "version": cfg.version,
        "checksum": cfg.checksum,
        "configuration": cfg.payload,
    }


@router.get("/control-plane/model-manifest")
async def get_model_manifest(gateway_id: str, db: AsyncSession = Depends(get_db)):
    """
    Returns latest active model manifest with checksum and artifact distribution URL for gateway ZTP flow.
    """
    stmt = select(ModelManifest).where(ModelManifest.active == True).order_by(ModelManifest.created_at.desc()).limit(1)
    res = await db.execute(stmt)
    manifest = res.scalar_one_or_none()

    if not manifest:
        # Default manifest fallback
        manifest = ModelManifest(
            model_id="MOD-QWEN-2.5-CODER",
            name="Qwen 2.5 Coder Edge 7B",
            version="1.0.0",
            provider="ollama",
            runtime="ollama",
            architecture="Qwen2.5-Coder",
            quantization="Q4_K_M",
            checksum="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            artifact_url="http://control-plane.internal/models/qwen2.5-coder-7b-q4.bin",
            config_hash="cfg_hash_default",
            compatibility_requirements={"min_vram_mb": 2048},
            active=True,
        )
        db.add(manifest)
        await db.commit()

    return {
        "gateway_id": gateway_id,
        "model_id": manifest.model_id,
        "version": manifest.version,
        "runtime": manifest.runtime,
        "architecture": manifest.architecture,
        "quantization": manifest.quantization,
        "checksum": manifest.checksum,
        "artifact_url": manifest.artifact_url,
        "compatibility_requirements": manifest.compatibility_requirements,
    }


@router.post("/control-plane/deployment-status")
async def report_deployment_status(report: DeploymentStatusReport, db: AsyncSession = Depends(get_db)):
    """
    Gateway reports deployment progression status (CHECKSUM_FAILED, HEALTHY, ROLLED_BACK, etc.).
    """
    stmt = select(DeploymentTarget).where(
        DeploymentTarget.deployment_id == report.deployment_id,
        DeploymentTarget.gateway_id == report.gateway_id,
    )
    res = await db.execute(stmt)
    dt = res.scalar_one_or_none()

    if not dt:
        # Create deployment target record if not pre-seeded
        dt = DeploymentTarget(
            target_id=f"TGT-{uuid.uuid4().hex[:8].upper()}",
            deployment_id=report.deployment_id,
            gateway_id=report.gateway_id,
            plant_id="PLANT-01",
            status=report.status,
            error_message=report.error_message,
        )
        db.add(dt)
    else:
        dt.status = report.status
        dt.error_message = report.error_message
        dt.updated_at = utc_now()

    await db.commit()
    return {"status": "ACK", "gateway_id": report.gateway_id, "deployment_status": report.status}


# --- Staged Rollout Endpoints ---

@router.post("/control-plane/rollout/create")
async def create_staged_rollout(req: CreateRolloutRequest, db: AsyncSession = Depends(get_db)):
    rollout = await rollout_engine.create_rollout(
        db=db,
        deployment_id=req.deployment_id,
        name=req.name,
        canary_plant_id=req.canary_plant_id,
        canary_ratio=req.canary_ratio,
        safety_thresholds=req.safety_thresholds,
    )
    return {"status": "CREATED", "rollout_id": rollout.rollout_id, "state": rollout.state}


@router.post("/control-plane/rollout/{rollout_id}/start-canary")
async def start_canary(rollout_id: str, db: AsyncSession = Depends(get_db)):
    rollout = await rollout_engine.start_canary_phase(db, rollout_id)
    return {"status": "CANARY_STARTED", "rollout_id": rollout.rollout_id, "state": rollout.state}


@router.post("/control-plane/rollout/{rollout_id}/evaluate")
async def evaluate_rollout_gates(rollout_id: str, db: AsyncSession = Depends(get_db)):
    res = await rollout_engine.evaluate_rollout_gates(db, rollout_id)
    return res


@router.post("/control-plane/rollout/{rollout_id}/promote")
async def promote_rollout(rollout_id: str, db: AsyncSession = Depends(get_db)):
    rollout = await rollout_engine.promote_expanding(db, rollout_id)
    return {"status": "PROMOTED", "rollout_id": rollout.rollout_id, "state": rollout.state}


@router.post("/control-plane/rollout/{rollout_id}/rollback")
async def rollback_rollout(rollout_id: str, reason: str = "Operator trigger", db: AsyncSession = Depends(get_db)):
    rollout = await rollout_engine.trigger_rollback(db, rollout_id, reason=reason)
    return {"status": "ROLLED_BACK", "rollout_id": rollout.rollout_id, "state": rollout.state, "reason": reason}
