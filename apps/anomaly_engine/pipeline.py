from collections import defaultdict
from typing import Dict, List, Optional

from apps.anomaly_engine.detectors import BaseAnomalyDetector, RollingRobustZScoreDetector, SingleAnomalyDetection
from apps.anomaly_engine.trigger_policy import CompositeAnomalyEvent, CompositeMultiSignalDetector, TriggerPolicyManager
from packages.schemas.canonical import CanonicalTelemetryEnvelope


class DeterministicAnomalyEnginePipeline:
    """
    Complete end-to-end anomaly detection pipeline:
    Raw Telemetry Envelope -> Sensor Quality Validation -> Feature History Buffering ->
    Pluggable Detector -> Normalized Anomaly Score -> Trigger Policy -> Composite Event Correlation.
    """

    def __init__(self, default_detector: Optional[BaseAnomalyDetector] = None):
        self.default_detector = default_detector or RollingRobustZScoreDetector(threshold=3.0, warmup_period=5)
        self.trigger_policy = TriggerPolicyManager()
        self.composite_detector = CompositeMultiSignalDetector(window_seconds=60)

        # Per-asset, per-metric custom detector overrides
        # Key: (asset_id, metric) -> BaseAnomalyDetector
        self.custom_detectors: Dict[tuple[str, str], BaseAnomalyDetector] = {}

        # History storage for rolling baseline computation
        # Key: (asset_id, metric) -> List[float]
        self.history: Dict[tuple[str, str], List[float]] = defaultdict(list)

    def register_custom_detector(self, asset_id: str, metric: str, detector: BaseAnomalyDetector) -> None:
        self.custom_detectors[(asset_id, metric)] = detector

    def process_envelope(
        self, envelope: CanonicalTelemetryEnvelope
    ) -> tuple[Optional[SingleAnomalyDetection], Optional[CompositeAnomalyEvent]]:
        key = (envelope.asset_id, envelope.metric)
        hist = self.history[key]

        # Select custom or default detector
        detector = self.custom_detectors.get(key, self.default_detector)

        # Perform anomaly detection
        detection = detector.detect(envelope, hist)

        # Update historical window after detection
        hist.append(envelope.value)
        if len(hist) > 500:
            hist.pop(0)

        # Evaluate against trigger policy (cooldown, hysteresis, deduplication)
        triggered_detection = self.trigger_policy.evaluate(detection)

        composite_event = None
        if triggered_detection:
            # Check for multi-signal correlation
            composite_event = self.composite_detector.process_detection(triggered_detection)

        return triggered_detection, composite_event
