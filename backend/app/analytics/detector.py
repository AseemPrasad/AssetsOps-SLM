import uuid
import numpy as np
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from sklearn.ensemble import IsolationForest
from pydantic import BaseModel

class AnomalyResult(BaseModel):
    anomaly_id: str
    equipment_id: str
    timestamp: datetime
    metric_name: str
    anomaly_score: float # Raw z-score or decision function value
    is_calibrated: bool = False # Explicitly false unless probability-calibrated
    algorithm: str
    threshold: float
    is_anomaly: bool
    severity: str
    details: Dict[str, Any]

class DeterministicAnomalyDetector:
    """
    Deterministic anomaly detection combining:
    1. Rolling Z-Score / Dynamic thresholding
    2. scikit-learn Isolation Forest on multi-metric feature vectors
    3. ISO 10816 vibration severity zone rules
    """

    # Domain thresholds based on ISO 10816 standards for industrial machinery
    DOMAIN_THRESHOLDS = {
        "vibration_rms": {"warning": 4.5, "alarm": 7.1}, # mm/s
        "bearing_temperature": {"warning": 65.0, "alarm": 85.0}, # °C
        "exhaust_temperature": {"warning": 680.0, "alarm": 720.0}, # °C
        "discharge_pressure": {"warning": 6.5, "alarm": 8.5}, # bar
    }

    def detect_zscore_anomaly(
        self,
        equipment_id: str,
        metric_name: str,
        current_value: float,
        historical_values: List[float],
        timestamp: Optional[datetime] = None
    ) -> AnomalyResult:
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)

        if len(historical_values) < 5:
            # Baseline insufficient -> fallback to domain threshold check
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
                details={"reason": "Domain static threshold evaluation", "current_value": current_value}
            )

        arr = np.array(historical_values)
        mean = float(np.mean(arr))
        std = float(np.std(arr))
        if std < 1e-6:
            std = 1e-6

        z_score = abs(current_value - mean) / std
        threshold = 3.0 # 3-sigma rule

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
            is_calibrated=False, # Z-score is an unbounded distance score, not a probability
            algorithm="RollingZScore",
            threshold=threshold,
            is_anomaly=is_anom,
            severity=severity,
            details={
                "mean": round(mean, 3),
                "std": round(std, 3),
                "z_score": round(z_score, 3),
                "current_value": current_value
            }
        )

    def detect_multivariate_isolation_forest(
        self,
        equipment_id: str,
        current_vector: List[float],
        historical_matrix: List[List[float]],
        feature_names: List[str],
        timestamp: Optional[datetime] = None
    ) -> AnomalyResult:
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)

        if len(historical_matrix) < 10:
            return self.detect_zscore_anomaly(
                equipment_id=equipment_id,
                metric_name=feature_names[0] if feature_names else "multivariate",
                current_value=current_vector[0] if current_vector else 0.0,
                historical_values=[h[0] for h in historical_matrix] if historical_matrix else []
            )

        X_train = np.array(historical_matrix)
        X_curr = np.array([current_vector])

        clf = IsolationForest(n_estimators=50, random_state=42, contamination=0.05)
        clf.fit(X_train)

        # Decision function: negative values indicate anomalies
        score = float(clf.decision_function(X_curr)[0])
        pred = int(clf.predict(X_curr)[0]) # -1 for anomaly, 1 for normal

        is_anom = pred == -1
        # Convert decision function score to a positive anomaly severity index (non-probability)
        severity_index = max(0.0, -score * 10)

        severity = "HIGH" if severity_index > 2.0 else ("MEDIUM" if is_anom else "LOW")

        return AnomalyResult(
            anomaly_id=f"ANOM-{uuid.uuid4().hex[:8].upper()}",
            equipment_id=equipment_id,
            timestamp=timestamp,
            metric_name="multivariate_sensor_vector",
            anomaly_score=round(severity_index, 3),
            is_calibrated=False,
            algorithm="IsolationForest",
            threshold=0.0,
            is_anomaly=is_anom,
            severity=severity,
            details={
                "raw_decision_score": round(score, 4),
                "features": feature_names,
                "current_values": current_vector
            }
        )
