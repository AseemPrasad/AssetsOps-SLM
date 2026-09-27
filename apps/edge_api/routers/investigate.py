import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.evidence.bus import EvidenceBusService
from database.connection import get_db
from models.db import Asset, StructuredEvidenceObject as DBSEO, TelemetryPoint, User, utc_now
from packages.audit.audit_logger import AuditLogger
from packages.auth.security import UserRole, decode_access_token
from packages.config import settings
from packages.schemas.seo import SEOBuilder, SEOModel
from packages.slm_runtime.provider import get_slm_provider
from packages.slm_runtime.tool_call_engine import ConstrainedSLMEngine

logger = logging.getLogger("assetops.edge_api.investigate")
audit_logger = AuditLogger()

router = APIRouter(prefix="/investigate", tags=["Investigation"])


# ---------------------------------------------------------------------------
# Input / Output Pydantic Schemas
# ---------------------------------------------------------------------------
class InvestigateRequest(BaseModel):
    asset_id: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    query_text: str = Field(..., min_length=1, max_length=512)


class InvestigateResponse(BaseModel):
    investigation_id: str
    response: str
    evidence: List[Dict[str, Any]]
    tool_calls: List[Dict[str, Any]]
    fallback: bool
    model_version: str
    latency_ms: float
    request_id: str
    correlation_id: str


# ---------------------------------------------------------------------------
# Authentication & Asset Authorization Dependency
# ---------------------------------------------------------------------------
async def get_current_user_role(
    authorization: Optional[str] = Header(None),
) -> tuple[UserRole, str, Optional[List[str]]]:
    """Authenticates user role, actor identity, and zone restrictions."""
    actor_id = "USR-OPR-DEV"
    role = UserRole.TECHNICIAN
    allowed_zones = None

    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        try:
            payload = decode_access_token(token)
            actor_id = payload.sub
            role = payload.role
            allowed_zones = payload.allowed_zones
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials.",
            )

    return role, actor_id, allowed_zones


# ---------------------------------------------------------------------------
# Primary Endpoint: POST /api/v1/investigate
# ---------------------------------------------------------------------------
@router.post("", response_model=InvestigateResponse)
async def run_investigation(
    req: InvestigateRequest,
    x_request_id: Optional[str] = Header(None),
    x_correlation_id: Optional[str] = Header(None),
    auth_data: tuple[UserRole, str, Optional[List[str]]] = Depends(get_current_user_role),
    db: AsyncSession = Depends(get_db),
):
    start_time = time.perf_counter()
    user_role, actor_id, allowed_zones = auth_data

    request_id = x_request_id or f"REQ-{uuid.uuid4().hex[:8].upper()}"
    correlation_id = x_correlation_id or f"CORR-{uuid.uuid4().hex[:8].upper()}"
    investigation_id = f"INV-{uuid.uuid4().hex[:8].upper()}"

    # Verify Asset Authorization
    stmt_asset = select(Asset).where(Asset.asset_id == req.asset_id)
    res_asset = await db.execute(stmt_asset)
    asset_obj = res_asset.scalar_one_or_none()

    if not asset_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asset '{req.asset_id}' not found or access unauthorized.",
        )

    # Cross-zone access restriction
    if allowed_zones and asset_obj.zone_id not in allowed_zones:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: Asset '{req.asset_id}' belongs to zone '{asset_obj.zone_id}' which is outside allowed zones {allowed_zones}.",
        )

    # 1. Fetch Latest Relevant SEO or Construct Fallback SEO from Telemetry
    seo_model: Optional[SEOModel] = None
    seo_evidence_sources: List[Dict[str, Any]] = []

    try:
        stmt_seo = select(DBSEO).where(DBSEO.asset_id == req.asset_id).order_by(DBSEO.timestamp.desc()).limit(1)
        res_seo = await db.execute(stmt_seo)
        db_seo = res_seo.scalar_one_or_none()

        if db_seo:
            # Map database record into SEOModel
            seo_model = SEOModel(
                evidence_id=db_seo.event_id,
                version=db_seo.schema_version,
                anomaly_id=db_seo.event_id,
                equipment_id=db_seo.asset_id,
                timestamp=db_seo.timestamp,
                timeframe_start=db_seo.timestamp,
                timeframe_end=db_seo.timestamp,
                telemetry_snapshot={},
                anomaly_metrics={"anomaly_score": db_seo.anomaly_score, "algorithm": "RollingZScore"},
                candidate_rules=[],
                system_status={"equipment_name": req.asset_id, "status": "OPERATIONAL"},
                derived_metrics=db_seo.derived_metrics or {},
            )
            seo_evidence_sources = db_seo.evidence_sources or []
        else:
            # Construct synthetic SEO from latest telemetry points if DB SEO missing
            stmt_telemetry = (
                select(TelemetryPoint)
                .where(TelemetryPoint.asset_id == req.asset_id)
                .order_by(TelemetryPoint.timestamp.desc())
                .limit(20)
            )
            res_tel = await db.execute(stmt_telemetry)
            telemetry_points = list(res_tel.scalars().all())

            historical_dicts = [
                {
                    "metric_name": p.metric_name,
                    "value": p.value,
                    "unit": p.unit,
                    "timestamp": p.timestamp.isoformat(),
                }
                for p in telemetry_points
            ]

            seo_model = SEOBuilder.build(
                anomaly=type(
                    "Anom", (), {"anomaly_id": f"ANOM-SYNTH-{req.asset_id}", "equipment_id": req.asset_id, "timestamp": utc_now()}
                )(),
                equipment_info={"name": req.asset_id, "asset_type": "Rotating Equipment", "status": "OPERATIONAL"},
                historical_telemetry=historical_dicts,
                candidate_rules=[],
            )
            seo_evidence_sources = [{"source_type": "telemetry", "source_id": req.asset_id}]
    except Exception as err:
        logger.error(f"Failed to retrieve or construct SEO for asset '{req.asset_id}': {err}")
        # Build minimal safety fallback SEO
        seo_model = SEOModel(
            evidence_id=f"SEO-ERR-{req.asset_id}",
            version="1.0.0",
            anomaly_id=f"ANOM-ERR-{req.asset_id}",
            equipment_id=req.asset_id,
            timestamp=None,
            timeframe_start=None,
            timeframe_end=None,
            telemetry_snapshot={},
            anomaly_metrics={"anomaly_score": 0.0},
            candidate_rules=[],
            system_status={"equipment_name": req.asset_id},
            derived_metrics={},
        )

    # 2. Invoke Orchestration Engine (SLM generation or deterministic fallback)
    from packages.auth.sanitizer import sanitize_evidence_object, sanitize_untrusted_text
    from packages.slm_runtime import provider as prov_mod

    sanitized_query = sanitize_untrusted_text(req.query_text)
    provider = prov_mod.get_slm_provider()
    engine = ConstrainedSLMEngine(provider=provider)

    inv_result = await engine.run_investigation(
        user_query=sanitized_query,
        seo=seo_model,
        db=db,
        user_role=user_role,
        investigation_id=investigation_id,
    )

    latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
    is_fallback = inv_result.status == "FALLBACK"

    # 3. Format Tool Execution Trace & Sanitize Outputs
    formatted_tool_calls = [
        {
            "tool_name": step.tool_name,
            "tool_args": step.tool_args,
            "status": step.status,
            "error_message": step.error_message,
        }
        for step in inv_result.tool_trace
    ]
    sanitized_response = sanitize_untrusted_text(inv_result.final_response)
    sanitized_evidence = sanitize_evidence_object(seo_evidence_sources)

    # 4. Record Comprehensive Audit Log
    model_ver = provider.config.model_name if hasattr(provider, "config") else settings.SLM_MODEL_NAME
    try:
        await audit_logger.log_event(
            db=db,
            actor_id=actor_id,
            actor_role=user_role.value,
            action="INVESTIGATE_ASSET",
            resource=req.asset_id,
            request_payload={
                "operator_id": actor_id,
                "asset_id": req.asset_id,
                "input_query": sanitized_query,
                "request_id": request_id,
                "correlation_id": correlation_id,
                "seo_id": seo_model.evidence_id if seo_model else "N/A",
            },
            result_status=inv_result.status,
            result_payload={
                "investigation_id": investigation_id,
                "model_version": model_ver,
                "system_prompt_version": settings.VERSION,
                "tool_calls": formatted_tool_calls,
                "final_response": sanitized_response,
                "fallback": is_fallback,
                "total_latency_ms": latency_ms,
                "error_status": inv_result.error_details if is_fallback else None,
            },
        )

        # Queue selective non-raw outbox sync event
        from packages.outbox.sync_service import EventOutboxService
        outbox_svc = EventOutboxService()
        await outbox_svc.record_outbox_event(
            db=db,
            aggregate_type="INVESTIGATION",
            aggregate_id=investigation_id,
            event_type="INVESTIGATION_COMPLETED",
            payload={
                "asset_id": req.asset_id,
                "status": inv_result.status,
                "fallback": is_fallback,
                "latency_ms": latency_ms,
            },
            event_id=f"EVT-{investigation_id}",
        )
    except Exception as audit_err:
        logger.error(f"Audit / outbox log recording failed: {audit_err}")

    # 5. Return Structured Response
    return InvestigateResponse(
        investigation_id=investigation_id,
        response=sanitized_response,
        evidence=sanitized_evidence,
        tool_calls=formatted_tool_calls,
        fallback=is_fallback,
        model_version=provider.config.model_name if hasattr(provider, "config") else settings.SLM_MODEL_NAME,
        latency_ms=latency_ms,
        request_id=request_id,
        correlation_id=correlation_id,
    )
