import time
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.database import get_db
from backend.app.db.models import StructuredEvidenceObject, Anomaly, Equipment, Telemetry
from backend.app.core.security import TokenPayload, UserRole
from backend.app.api.v1.auth import get_current_user
from backend.app.evidence.seo_builder import SEOBuilder
from backend.app.analytics.detector import AnomalyResult
from backend.app.slm.tool_call_engine import ConstrainedSLMEngine, InvestigationResult
from backend.app.audit.audit_logger import AuditLogger
from backend.app.watchdog.watchdog import global_watchdog

router = APIRouter(prefix="/investigate", tags=["Investigation"])
slm_engine = ConstrainedSLMEngine()
audit_logger = AuditLogger()

class InvestigationRequest(BaseModel):
    user_query: str = Field(..., max_length=512)
    equipment_id: str = Field(default="PUMP-101", max_length=64)
    evidence_id: Optional[str] = Field(default=None, max_length=64)

@router.post("", response_model=InvestigationResult)
async def run_investigation(
    req: InvestigationRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    investigation_id = f"INV-{uuid.uuid4().hex[:8].upper()}"
    t0 = time.perf_counter()

    # 1. Resolve or Build SEO
    seo_model = None
    if req.evidence_id:
        stmt = select(StructuredEvidenceObject).where(StructuredEvidenceObject.evidence_id == req.evidence_id)
        res = await db.execute(stmt)
        seo_db = res.scalar_one_or_none()
        if seo_db:
            from backend.app.evidence.seo_builder import SEOModel
            seo_model = SEOModel(
                evidence_id=seo_db.evidence_id,
                version=seo_db.version,
                anomaly_id=seo_db.anomaly_id,
                equipment_id=seo_db.equipment_id,
                timestamp=seo_db.timestamp,
                timeframe_start=seo_db.timeframe_start,
                timeframe_end=seo_db.timeframe_end,
                telemetry_snapshot=seo_db.telemetry_snapshot,
                anomaly_metrics=seo_db.anomaly_metrics,
                candidate_rules=seo_db.candidate_rules,
                system_status=seo_db.system_status,
                derived_metrics={}
            )

    if not seo_model:
        # Generate on-the-fly SEO for equipment
        anom_stmt = select(Anomaly).where(Anomaly.equipment_id == req.equipment_id).order_by(Anomaly.timestamp.desc()).limit(1)
        anom_res = await db.execute(anom_stmt)
        anom = anom_res.scalar_one_or_none()

        anom_result = AnomalyResult(
            anomaly_id=anom.anomaly_id if anom else f"ANOM-{uuid.uuid4().hex[:8].upper()}",
            equipment_id=req.equipment_id,
            timestamp=anom.timestamp if anom else datetime.now(timezone.utc),
            metric_name=anom.metric_name if anom else "vibration_rms",
            anomaly_score=anom.anomaly_score if anom else 4.2,
            is_calibrated=anom.is_calibrated if anom else False,
            algorithm=anom.algorithm if anom else "RollingZScore",
            threshold=anom.threshold if anom else 3.0,
            is_anomaly=True,
            severity=anom.severity if anom else "HIGH",
            details={}
        )

        tel_stmt = select(Telemetry).where(Telemetry.equipment_id == req.equipment_id).order_by(Telemetry.timestamp.desc()).limit(50)
        tel_res = await db.execute(tel_stmt)
        tel_records = [{"metric_name": t.metric_name, "value": t.value, "unit": t.unit} for t in tel_res.scalars().all()]

        seo_model = SEOBuilder.build(
            anomaly=anom_result,
            equipment_info={"name": f"Asset {req.equipment_id}", "asset_type": "Pump", "location": "Bay 1"},
            historical_telemetry=tel_records,
            candidate_rules=[{"rule_id": "ISO-10816", "status": "ALERT"}]
        )

    # 2. Execute SLM Tool-Call Investigation Engine
    result = await slm_engine.run_investigation(
        user_query=req.user_query,
        seo=seo_model,
        db=db,
        user_role=current_user.role,
        investigation_id=investigation_id
    )

    latency = time.perf_counter() - t0
    global_watchdog.record_request(latency_seconds=latency, success=(result.status == "SUCCESS"))

    # 3. Log event into append-only tamper-evident audit trail
    await audit_logger.log_event(
        db=db,
        actor_id=current_user.sub,
        actor_role=current_user.role.value,
        action="INVESTIGATE_ANOMALY",
        resource=f"equipment:{req.equipment_id}",
        request_payload={"user_query": req.user_query, "evidence_id": seo_model.evidence_id},
        result_status=result.status,
        result_payload={"investigation_id": result.investigation_id, "tool_count": len(result.tool_trace)}
    )

    return result
