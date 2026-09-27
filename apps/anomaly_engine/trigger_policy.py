import logging
from collections import defaultdict, deque
from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel

from apps.anomaly_engine.detectors import SingleAnomalyDetection
from packages.schemas.canonical import QualityStatus

logger = logging.getLogger("assetops.anomaly.trigger")


class TriggerPolicyConfig(BaseModel):
    threshold: float = 3.0
    hysteresis_threshold: float = 2.2  # Lower threshold to clear anomaly state
    cooldown_seconds: int = 300  # Cooldown period before repeating alert for same asset/metric
    consecutive_points: int = 2  # Consecutive anomalous readings required to trigger event


class TriggerState(BaseModel):
    is_active: bool = False
    consecutive_count: int = 0
    last_triggered_at: Optional[datetime] = None


class TriggerPolicyManager:
    """
    Manages thresholding, hysteresis, cooldown, and deduplication for individual anomaly signals.
    Prevents alert storms by requiring consecutive violations and enforcing cooldown periods.
    """

    def __init__(self, config: Optional[TriggerPolicyConfig] = None):
        self.config = config or TriggerPolicyConfig()
        # Key: (asset_id, metric) -> TriggerState
        self.states: Dict[tuple[str, str], TriggerState] = defaultdict(TriggerState)

    def evaluate(self, detection: SingleAnomalyDetection) -> Optional[SingleAnomalyDetection]:
        if detection.quality == QualityStatus.BAD:
            return None

        key = (detection.asset_id, detection.metric)
        state = self.states[key]
        now = detection.timestamp

        # Check cooldown period
        if state.last_triggered_at and (now - state.last_triggered_at).total_seconds() < self.config.cooldown_seconds:
            logger.debug(f"Anomaly ignored due to cooldown policy for {key}")
            return None

        if detection.raw_anomaly_score >= self.config.threshold or detection.normalized_score >= 0.6:
            state.consecutive_count += 1
            if state.consecutive_count >= self.config.consecutive_points:
                state.is_active = True
                state.last_triggered_at = now
                state.consecutive_count = 0  # Reset counter after triggering
                return detection
        else:
            # Hysteresis recovery check
            if state.is_active and detection.raw_anomaly_score < self.config.hysteresis_threshold:
                state.is_active = False
                state.consecutive_count = 0
            elif not state.is_active:
                state.consecutive_count = max(0, state.consecutive_count - 1)

        return None


class CompositeAnomalyEvent(BaseModel):
    composite_event_id: str
    asset_id: str
    timestamp: datetime
    primary_metric: str
    metrics_affected: List[str]
    max_normalized_score: float
    evidence_dimensions: List[SingleAnomalyDetection]
    composite_pattern: str  # e.g., "BEARING_THERMAL_VIBRATION_DEGRADATION"


class CompositeMultiSignalDetector:
    """
    Correlates multiple single-signal anomaly detections within a time window for the same asset.
    Groups correlated vibration, temperature, current, and pressure anomalies into a single composite event.
    """

    def __init__(self, window_seconds: int = 60):
        self.window_seconds = window_seconds
        # Key: asset_id -> deque of SingleAnomalyDetection
        self.buffer: Dict[str, deque[SingleAnomalyDetection]] = defaultdict(deque)

    def process_detection(self, detection: SingleAnomalyDetection) -> Optional[CompositeAnomalyEvent]:
        asset_id = detection.asset_id
        now = detection.timestamp
        win_buf = self.buffer[asset_id]

        # Enqueue new detection
        win_buf.append(detection)

        # Evict old detections outside the time window
        while win_buf and (now - win_buf[0].timestamp).total_seconds() > self.window_seconds:
            win_buf.popleft()

        # If multiple metrics affected within window, create composite event
        affected_metrics = list({d.metric for d in win_buf})
        if len(affected_metrics) >= 2:
            import uuid

            detections_list = list(win_buf)
            win_buf.clear()  # Clear window once composite event is constructed

            max_score = max(d.normalized_score for d in detections_list)
            primary_d = max(detections_list, key=lambda d: d.normalized_score)

            # Determine composite pattern name
            pattern = f"CORRELATED_MULTI_SIGNAL_{'_AND_'.join(sorted(affected_metrics)).upper()}"

            return CompositeAnomalyEvent(
                composite_event_id=f"EVT-COMP-{uuid.uuid4().hex[:8].upper()}",
                asset_id=asset_id,
                timestamp=now,
                primary_metric=primary_d.metric,
                metrics_affected=affected_metrics,
                max_normalized_score=max_score,
                evidence_dimensions=detections_list,
                composite_pattern=pattern,
            )

        return None
