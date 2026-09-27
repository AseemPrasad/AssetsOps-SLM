import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
from pydantic import BaseModel


class AnomalyResult(BaseModel):
    anomaly_id: str
    equipment_id: str
    timestamp: datetime
    metric_name: str
    anomaly_score: float
    is_calibrated: bool = False
    algorithm: str
    threshold: float
    is_anomaly: bool
    severity: str
    details: Dict[str, Any]


class DeterministicAnomalyDetector:
    DOMAIN_THRESHOLDS = {
        "vibration_rms": {"warning": 4.5, "alarm": 7.1},
        "bearing_temperature": {"warning": 65.0, "alarm": 85.0},
        "exhaust_temperature": {"warning": 680.0, "alarm": 720.0},
        "discharge_pressure": {"warning": 6.5, "alarm": 8.5},
    }

    def detect_zscore_anomaly(
        self,
        equipment_id: str,
        metric_name: str,
        current_value: float,
        historical_values: List[float],
        timestamp: Optional[datetime] = None,
    ) -> AnomalyResult:
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)

        if len(historical_values) < 5:
            domain = self.DOMAIN_THRESHOLDS.get(metric_name, {"warning": 100.0, "alarm": 200.0})
            is_anom = current_value >= domain["warning"]
            severity = "HIGH" if current_value >= domain["alarm"] else ("MEDIUM" if is_anom else "LOW")
            return AnomalyResult(
                anomaly_id=f"ANOM-{uuid.uuid4().hex[:8].upper()}",
                equipment_id=equipment_id,
                timestamp=timestamp,
                metric_name=metric_name,
                anomaly_score=round(current_value / domain["warning"], 3),
                is_calibrated=False,
                algorithm="DomainThreshold",
                threshold=domain["warning"],
                is_anomaly=is_anom,
                severity=severity,
                details={"reason": "Domain static threshold evaluation", "current_value": current_value},
            )

        arr = np.array(historical_values)
        mean = float(np.mean(arr))
        std = float(np.std(arr))
        if std < 1e-6:
            std = 1e-6

        z_score = abs(current_value - mean) / std
        threshold = 3.0

        is_anom = z_score >= threshold
        if z_score >= 4.5:
            severity = "HIGH"
        elif z_score >= 3.0:
            severity = "MEDIUM"
        else:
            severity = "LOW"

        return AnomalyResult(
            anomaly_id=f"ANOM-{uuid.uuid4().hex[:8].upper()}",
            equipment_id=equipment_id,
            timestamp=timestamp,
            metric_name=metric_name,
            anomaly_score=round(z_score, 3),
            is_calibrated=False,
            algorithm="RollingZScore",
            threshold=threshold,
            is_anomaly=is_anom,
            severity=severity,
            details={
                "mean": round(mean, 3),
                "std": round(std, 3),
                "z_score": round(z_score, 3),
                "current_value": current_value,
            },
        )
