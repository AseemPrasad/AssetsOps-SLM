import logging
from typing import List

from sqlalchemy.ext.asyncio import AsyncSession

from apps.anomaly_engine.detector import DeterministicAnomalyDetector
from apps.simulator.engine import SimulatedTelemetryPoint
from models.db import AnomalyEvent
from models.db import TelemetryPoint as DBTelemetryPoint

logger = logging.getLogger("assetops.simulator.db")
detector = DeterministicAnomalyDetector()


class DirectDBIngester:
    """Direct database ingestion mode for tests and demonstration datasets."""

    @staticmethod
    async def ingest_points(db: AsyncSession, points: List[SimulatedTelemetryPoint]) -> int:
        ingested = 0
        for pt in points:
            db_pt = DBTelemetryPoint(
                sensor_id=pt.sensor_id,
                asset_id=pt.asset_id,
                timestamp=pt.timestamp,
                metric_name=pt.metric_name,
                value=pt.value,
                unit=pt.unit,
            )
            db.add(db_pt)
            ingested += 1

            # Detect anomaly if present or if scenario injected
            if pt.is_anomaly:
                anom_res = detector.detect_zscore_anomaly(
                    equipment_id=pt.asset_id,
                    metric_name=pt.metric_name,
                    current_value=pt.value,
                    historical_values=[pt.value * 0.3, pt.value * 0.35, pt.value * 0.32],
                    timestamp=pt.timestamp,
                )
                anom_evt = AnomalyEvent(
                    event_id=anom_res.anomaly_id,
                    asset_id=pt.asset_id,
                    sensor_id=pt.sensor_id,
                    timestamp=pt.timestamp,
                    metric_name=pt.metric_name,
                    anomaly_score=min(1.0, anom_res.anomaly_score / 5.0),  # Bound to [0.0, 1.0]
                    is_calibrated=False,
                    detector_version="1.0.0",
                    algorithm=pt.anomaly_scenario or "SimulatorScenario",
                    threshold=3.0,
                    severity="HIGH",
                )
                db.add(anom_evt)

        await db.commit()
        return ingested
