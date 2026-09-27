from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.database import get_db
from backend.app.db.models import Anomaly

router = APIRouter(prefix="/anomalies", tags=["Anomalies"])

@router.get("/list")
async def list_anomalies(
    equipment_id: Optional[str] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Anomaly)
    if equipment_id:
        stmt = stmt.where(Anomaly.equipment_id == equipment_id)
    stmt = stmt.order_by(Anomaly.timestamp.desc()).limit(limit)

    res = await db.execute(stmt)
    anomalies = list(res.scalars().all())
    return [
        {
            "anomaly_id": a.anomaly_id,
            "equipment_id": a.equipment_id,
            "timestamp": a.timestamp.isoformat(),
            "metric_name": a.metric_name,
            "anomaly_score": a.anomaly_score,
            "is_calibrated": a.is_calibrated,
            "algorithm": a.algorithm,
            "threshold": a.threshold,
            "severity": a.severity,
            "status": a.status
        }
        for a in anomalies
    ]

@router.get("/{anomaly_id}")
async def get_anomaly_details(anomaly_id: str, db: AsyncSession = Depends(get_db)):
    stmt = select(Anomaly).where(Anomaly.anomaly_id == anomaly_id)
    res = await db.execute(stmt)
    anom = res.scalar_one_or_none()
    if not anom:
        raise HTTPException(status_code=404, detail=f"Anomaly '{anomaly_id}' not found.")
    return {
        "anomaly_id": anom.anomaly_id,
        "equipment_id": anom.equipment_id,
        "timestamp": anom.timestamp.isoformat(),
        "metric_name": anom.metric_name,
        "anomaly_score": anom.anomaly_score,
        "is_calibrated": anom.is_calibrated,
        "algorithm": anom.algorithm,
        "threshold": anom.threshold,
        "severity": anom.severity,
        "status": anom.status
    }
