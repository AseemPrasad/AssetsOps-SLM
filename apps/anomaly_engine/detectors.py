import math
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional

import numpy as np
from pydantic import BaseModel, Field

from packages.schemas.canonical import CanonicalTelemetryEnvelope, QualityStatus


class AnomalyDetectorMetadata(BaseModel):
    detector_name: str
    detector_version: str = "1.0.0"
    config_version: str = "1.0.0"
    features_used: List[str]
    baseline_period_steps: int
    threshold: float


class SingleAnomalyDetection(BaseModel):
    anomaly_id: str
    asset_id: str
    sensor_id: str
    timestamp: datetime
    metric: str
    value: float
    raw_anomaly_score: float
    normalized_score: float  # Strictly bound [0.0, 1.0]
    is_anomaly: bool
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL
    quality: QualityStatus
    detector_meta: AnomalyDetectorMetadata
    details: Dict[str, Any] = Field(default_factory=dict)


class BaseAnomalyDetector(ABC):
    """Abstract Pluggable Anomaly Detector Interface."""

    def __init__(
        self,
        name: str,
        threshold: float = 3.0,
        warmup_period: int = 10,
        window_size: int = 50,
        version: str = "1.0.0",
    ):
        self.name = name
        self.threshold = threshold
        self.warmup_period = warmup_period
        self.window_size = window_size
        self.version = version

    @abstractmethod
    def fit_baseline(self, historical_values: List[float]) -> None:
        """Train or initialize baseline parameters using historical data."""
        pass

    @abstractmethod
    def detect(
        self,
        envelope: CanonicalTelemetryEnvelope,
        history: List[float],
    ) -> SingleAnomalyDetection:
        """Evaluate a telemetry point against historical window."""
        pass


class RollingRobustZScoreDetector(BaseAnomalyDetector):
    """
    Robust Z-Score Anomaly Detector using Median and Median Absolute Deviation (MAD).
    Handles non-Gaussian noise, rolling windows, and warm-up periods cleanly.
    """

    def __init__(
        self,
        threshold: float = 3.0,
        warmup_period: int = 5,
        window_size: int = 50,
    ):
        super().__init__(
            name="RollingRobustZScore",
            threshold=threshold,
            warmup_period=warmup_period,
            window_size=window_size,
            version="1.0.0",
        )
        self.baseline_median: Optional[float] = None
        self.baseline_mad: Optional[float] = None

    def fit_baseline(self, historical_values: List[float]) -> None:
        if len(historical_values) >= self.warmup_period:
            arr = np.array(historical_values)
            self.baseline_median = float(np.median(arr))
            mad = float(np.median(np.abs(arr - self.baseline_median)))
            self.baseline_mad = max(mad, 1e-6)

    def detect(
        self,
        envelope: CanonicalTelemetryEnvelope,
        history: List[float],
    ) -> SingleAnomalyDetection:
        val = envelope.value
        window = history[-self.window_size :] if len(history) > self.window_size else history

        # Skip bad quality measurements
        if envelope.quality == QualityStatus.BAD:
            return self._build_result(
                envelope=envelope,
                raw_score=0.0,
                norm_score=0.0,
                is_anomaly=False,
                severity="NONE",
                details={"reason": f"Filtered due to quality status: {envelope.quality}"},
            )

        # Warm-up check
        if len(window) < self.warmup_period:
            return self._build_result(
                envelope=envelope,
                raw_score=0.0,
                norm_score=0.0,
                is_anomaly=False,
                severity="NONE",
                details={"reason": "Warm-up period active", "samples": len(window)},
            )

        arr = np.array(window)
        median = self.baseline_median if self.baseline_median is not None else float(np.median(arr))
        mad = float(np.median(np.abs(arr - median)))
        if mad < 1e-6:
            mad = 1e-6

        # Robust Z-Score scaling factor: 0.6745 * (x - median) / MAD
        z_robust = abs(0.6745 * (val - median) / mad)

        # Score Normalization mapping to [0.0, 1.0] using Sigmoidal scaling around threshold
        # z=3.0 -> norm_score ~ 0.5; z>=6.0 -> norm_score ~ 0.95
        normalized_score = min(1.0, max(0.0, 1.0 / (1.0 + math.exp(-0.8 * (z_robust - self.threshold)))))

        is_anomaly = z_robust >= self.threshold

        if z_robust >= 5.0:
            severity = "HIGH"
        elif z_robust >= self.threshold:
            severity = "MEDIUM"
        else:
            severity = "LOW"

        return self._build_result(
            envelope=envelope,
            raw_score=round(z_robust, 4),
            norm_score=round(normalized_score, 4),
            is_anomaly=is_anomaly,
            severity=severity,
            details={
                "median": round(median, 4),
                "mad": round(mad, 4),
                "z_robust": round(z_robust, 4),
                "window_size": len(window),
            },
        )

    def _build_result(
        self,
        envelope: CanonicalTelemetryEnvelope,
        raw_score: float,
        norm_score: float,
        is_anomaly: bool,
        severity: str,
        details: Dict[str, Any],
    ) -> SingleAnomalyDetection:
        import uuid

        meta = AnomalyDetectorMetadata(
            detector_name=self.name,
            detector_version=self.version,
            config_version="1.0.0",
            features_used=[envelope.metric],
            baseline_period_steps=self.window_size,
            threshold=self.threshold,
        )

        return SingleAnomalyDetection(
            anomaly_id=f"ANOM-{uuid.uuid4().hex[:8].upper()}",
            asset_id=envelope.asset_id,
            sensor_id=envelope.sensor_id,
            timestamp=envelope.timestamp,
            metric=envelope.metric,
            value=envelope.value,
            raw_anomaly_score=raw_score,
            normalized_score=norm_score,
            is_anomaly=is_anomaly,
            severity=severity,
            quality=envelope.quality,
            detector_meta=meta,
            details=details,
        )


class IsolationForestDetector(BaseAnomalyDetector):
    """
    Isolation Forest Anomaly Detector using Scikit-Learn (or robust fallback estimator).
    Maps decision function to a clear normalized score in [0.0, 1.0].
    Isolation Forest raw score is NOT a probability.
    """

    def __init__(
        self,
        threshold: float = 0.65,
        warmup_period: int = 15,
        window_size: int = 100,
        contamination: float = 0.05,
    ):
        super().__init__(
            name="IsolationForest",
            threshold=threshold,
            warmup_period=warmup_period,
            window_size=window_size,
            version="1.0.0",
        )
        self.contamination = contamination
        self._model = None

    def fit_baseline(self, historical_values: List[float]) -> None:
        if len(historical_values) >= self.warmup_period:
            try:
                from sklearn.ensemble import IsolationForest

                X = np.array(historical_values).reshape(-1, 1)
                self._model = IsolationForest(contamination=self.contamination, random_state=42, n_estimators=50)
                self._model.fit(X)
            except ImportError:
                self._model = None

    def detect(
        self,
        envelope: CanonicalTelemetryEnvelope,
        history: List[float],
    ) -> SingleAnomalyDetection:
        val = envelope.value
        window = history[-self.window_size :] if len(history) > self.window_size else history

        if envelope.quality == QualityStatus.BAD or len(window) < self.warmup_period:
            return self._build_result(
                envelope=envelope,
                raw_score=0.0,
                norm_score=0.0,
                is_anomaly=False,
                severity="NONE",
                details={"reason": "Warmup or bad quality filtering"},
            )

        # Refit or use model
        try:
            from sklearn.ensemble import IsolationForest

            X_win = np.array(window).reshape(-1, 1)
            clf = IsolationForest(contamination=self.contamination, random_state=42, n_estimators=50)
            clf.fit(X_win)

            # decision_function gives negative values for anomalies, positive for normal
            score_raw = float(clf.decision_function([[val]])[0])
            # Normalize decision_function: typically ranges from -0.5 to +0.5
            # We map -0.5 -> 1.0 (highly anomalous) and +0.5 -> 0.0 (highly normal)
            norm_score = min(1.0, max(0.0, 0.5 - score_raw))
        except Exception:
            # Fallback heuristic if sklearn unavailable or error occurs
            arr = np.array(window)
            mean = float(np.mean(arr))
            std = float(np.std(arr)) if np.std(arr) > 1e-6 else 1e-6
            z = abs(val - mean) / std
            score_raw = -0.1 * z
            norm_score = min(1.0, max(0.0, z / 6.0))

        is_anomaly = norm_score >= self.threshold
        severity = "HIGH" if norm_score >= 0.85 else ("MEDIUM" if is_anomaly else "LOW")

        return self._build_result(
            envelope=envelope,
            raw_score=round(score_raw, 4),
            norm_score=round(norm_score, 4),
            is_anomaly=is_anomaly,
            severity=severity,
            details={
                "raw_decision_score": round(score_raw, 4),
                "note": "Raw score is decision distance, not probability",
            },
        )

    def _build_result(
        self,
        envelope: CanonicalTelemetryEnvelope,
        raw_score: float,
        norm_score: float,
        is_anomaly: bool,
        severity: str,
        details: Dict[str, Any],
    ) -> SingleAnomalyDetection:
        import uuid

        meta = AnomalyDetectorMetadata(
            detector_name=self.name,
            detector_version=self.version,
            config_version="1.0.0",
            features_used=[envelope.metric],
            baseline_period_steps=self.window_size,
            threshold=self.threshold,
        )

        return SingleAnomalyDetection(
            anomaly_id=f"ANOM-{uuid.uuid4().hex[:8].upper()}",
            asset_id=envelope.asset_id,
            sensor_id=envelope.sensor_id,
            timestamp=envelope.timestamp,
            metric=envelope.metric,
            value=envelope.value,
            raw_anomaly_score=raw_score,
            normalized_score=norm_score,
            is_anomaly=is_anomaly,
            severity=severity,
            quality=envelope.quality,
            detector_meta=meta,
            details=details,
        )
