from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.database import get_db
from backend.app.db.models import StructuredEvidenceObject, Anomaly, Equipment, Telemetry
from backend.app.evidence.seo_builder import SEOBuilder, SEOModel
from backend.app.analytics.detector import AnomalyResult

router = APIRouter(prefix="/evidence", tags=["Evidence"])

@router.get("/{evidence_id}")
async def get_evidence_object(evidence_id: str, db: AsyncSession = Depends(get_db)):
    stmt = select(StructuredEvidenceObject).where(StructuredEvidenceObject.evidence_id == evidence_id)
    res = await db.execute(stmt)
    seo = res.scalar_one_or_none()
    if not seo:
        raise HTTPException(status_code=404, detail=f"Structured Evidence Object '{evidence_id}' not found.")
    return {
        "evidence_id": seo.evidence_id,
        "version": seo.version,
        "anomaly_id": seo.anomaly_id,
        "equipment_id": seo.equipment_id,
        "timestamp": seo.timestamp.isoformat(),
        "telemetry_snapshot": seo.telemetry_snapshot,
        "anomaly_metrics": seo.anomaly_metrics,
        "candidate_rules": seo.candidate_rules,
        "system_status": seo.system_status,
        "created_at": seo.created_at.isoformat()
    }

@router.post("/build")
async def build_evidence_object(
    anomaly_id: str,
    db: AsyncSession = Depends(get_db)
):
    # Fetch anomaly
    anom_stmt = select(Anomaly).where(Anomaly.anomaly_id == anomaly_id)
    anom_res = await db.execute(anom_stmt)
    anom = anom_res.scalar_one_or_none()
    if not anom:
        raise HTTPException(status_code=404, detail=f"Anomaly '{anomaly_id}' not found.")

    # Fetch equipment
    eq_stmt = select(Equipment).where(Equipment.equipment_id == anom.equipment_id)
    eq_res = await db.execute(eq_stmt)
    eq = eq_res.scalar_one_or_none()
    eq_dict = {
        "name": eq.name if eq else "Centrifugal Pump PUMP-101",
        "asset_type": eq.asset_type if eq else "Pump",
        "location": eq.location if eq else "Plant 1 / Bay 4",
        "status": eq.status if eq else "OPERATIONAL"
    }

    # Fetch recent telemetry
    tel_stmt = select(Telemetry).where(
        Telemetry.equipment_id == anom.equipment_id
    ).order_by(Telemetry.timestamp.desc()).limit(100)
    tel_res = await db.execute(tel_stmt)
    telemetry_records = [
        {
            "metric_name": t.metric_name,
            "value": t.value,
            "unit": t.unit,
            "timestamp": t.timestamp.isoformat()
        }
        for t in tel_res.scalars().all()
    ]

    anomaly_result = AnomalyResult(
        anomaly_id=anom.anomaly_id,
        equipment_id=anom.equipment_id,
        timestamp=anom.timestamp,
        metric_name=anom.metric_name,
        anomaly_score=anom.anomaly_score,
        is_calibrated=anom.is_calibrated,
        algorithm=anom.algorithm,
        threshold=anom.threshold,
        is_anomaly=True,
        severity=anom.severity,
        details={"status": anom.status}
    )

    candidate_rules = [
        {"rule_id": "ISO-10816-3", "description": "Vibration severity threshold for Industrial Machines > 15 kW", "status": "TRIGGERED"}
    ]

    seo_model = SEOBuilder.build(
        anomaly=anomaly_result,
        equipment_info=eq_dict,
        historical_telemetry=telemetry_records,
        candidate_rules=candidate_rules
    )

    # Save to database
    db_seo = StructuredEvidenceObject(
        evidence_id=seo_model.evidence_id,
        version=seo_model.version,
        anomaly_id=seo_model.anomaly_id,
        equipment_id=seo_model.equipment_id,
        timestamp=seo_model.timestamp,
        timeframe_start=seo_model.timeframe_start,
        timeframe_end=seo_model.timeframe_end,
        telemetry_snapshot=seo_model.telemetry_snapshot,
        anomaly_metrics=seo_model.anomaly_metrics,
        candidate_rules=seo_model.candidate_rules,
        system_status=seo_model.system_status
    )
    db.add(db_seo)
    await db.commit()
    await db.refresh(db_seo)

    return seo_model.model_dump(mode="json")
