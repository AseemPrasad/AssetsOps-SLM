from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.database import get_db
from backend.app.db.models import Telemetry, Anomaly
from backend.app.simulator.telemetry_simulator import IndustrialTelemetrySimulator
from backend.app.analytics.detector import DeterministicAnomalyDetector

router = APIRouter(prefix="/telemetry", tags=["Telemetry"])
simulator = IndustrialTelemetrySimulator(seed=42)
detector = DeterministicAnomalyDetector()

class TelemetryIngressRequest(BaseModel):
    equipment_id: str
    metric_name: str
    value: float
    unit: str

class AnomalyInjectRequest(BaseModel):
    equipment_id: str
    anomaly_type: Optional[str] # "BEARING_DEGRADATION", "CAVITATION", "THERMAL_RUNAWAY", or None to clear

@router.get("/latest")
async def get_latest_telemetry(
    equipment_id: str = "PUMP-101",
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(Telemetry).where(
        Telemetry.equipment_id == equipment_id
    ).order_by(Telemetry.timestamp.desc()).limit(limit)

    res = await db.execute(stmt)
    records = list(res.scalars().all())
    return [
        {
            "id": r.id,
            "equipment_id": r.equipment_id,
            "timestamp": r.timestamp.isoformat(),
            "metric_name": r.metric_name,
            "value": r.value,
            "unit": r.unit
        }
        for r in records
    ]

@router.post("/simulator/step")
async def trigger_simulator_step(
    equipment_id: str = "PUMP-101",
    db: AsyncSession = Depends(get_db)
):
    now = datetime.now(timezone.utc)
    points = simulator.generate_step(equipment_id, timestamp=now)

    saved_telemetry = []
    anomalies_detected = []

    # Fetch recent history for z-score detector
    for pt in points:
        t_rec = Telemetry(
            equipment_id=pt.equipment_id,
            timestamp=pt.timestamp,
            metric_name=pt.metric_name,
            value=pt.value,
            unit=pt.unit
        )
        db.add(t_rec)

        # Query recent values for z-score
        history_stmt = select(Telemetry.value).where(
            Telemetry.equipment_id == pt.equipment_id,
            Telemetry.metric_name == pt.metric_name
        ).order_by(Telemetry.timestamp.desc()).limit(30)

        hist_res = await db.execute(history_stmt)
        hist_vals = list(hist_res.scalars().all())

        anom_res = detector.detect_zscore_anomaly(
            equipment_id=pt.equipment_id,
            metric_name=pt.metric_name,
            current_value=pt.value,
            historical_values=hist_vals,
            timestamp=pt.timestamp
        )

        if anom_res.is_anomaly:
            anom_rec = Anomaly(
                anomaly_id=anom_res.anomaly_id,
                equipment_id=anom_res.equipment_id,
                timestamp=anom_res.timestamp,
                metric_name=anom_res.metric_name,
                anomaly_score=anom_res.anomaly_score,
                is_calibrated=anom_res.is_calibrated,
                algorithm=anom_res.algorithm,
                threshold=anom_res.threshold,
                severity=anom_res.severity,
                status="ACTIVE"
            )
            db.add(anom_rec)
            anomalies_detected.append(anom_res.model_dump(mode="json"))

        saved_telemetry.append(pt.model_dump(mode="json"))

    await db.commit()
    return {
        "status": "SUCCESS",
        "points_generated": len(saved_telemetry),
        "anomalies_detected": anomalies_detected
    }

@router.post("/simulator/anomaly")
async def set_simulator_anomaly(req: AnomalyInjectRequest):
    simulator.set_anomaly(req.equipment_id, req.anomaly_type)
    return {
        "status": "SUCCESS",
        "equipment_id": req.equipment_id,
        "active_anomaly": req.anomaly_type
    }
