from datetime import datetime, timezone

import pytest

from apps.anomaly_engine.detectors import IsolationForestDetector, RollingRobustZScoreDetector
from apps.anomaly_engine.pipeline import DeterministicAnomalyEnginePipeline
from apps.anomaly_engine.trigger_policy import CompositeMultiSignalDetector, TriggerPolicyConfig, TriggerPolicyManager
from apps.simulator.engine import DeterministicPlantSimulator
from packages.schemas.canonical import CanonicalTelemetryEnvelope, QualityStatus


def test_rolling_robust_zscore_detector_normal_and_anomaly():
    detector = RollingRobustZScoreDetector(threshold=3.0, warmup_period=5)
    now = datetime.now(timezone.utc)

    history = [1.8, 1.85, 1.82, 1.84, 1.81, 1.83]
    detector.fit_baseline(history)

    # Normal reading
    normal_env = CanonicalTelemetryEnvelope(
        schema_version="1.0.0",
        timestamp=now,
        asset_id="PUMP-101",
        sensor_id="SENS-VIB-01",
        metric="vibration_rms",
        value=1.83,
        unit="mm/s",
        quality=QualityStatus.GOOD,
    )
    res_norm = detector.detect(normal_env, history)
    assert res_norm.is_anomaly is False
    assert res_norm.normalized_score < 0.5

    # Anomalous reading (huge jump to 9.5 mm/s)
    anom_env = CanonicalTelemetryEnvelope(
        schema_version="1.0.0",
        timestamp=now,
        asset_id="PUMP-101",
        sensor_id="SENS-VIB-01",
        metric="vibration_rms",
        value=9.5,
        unit="mm/s",
        quality=QualityStatus.GOOD,
    )
    res_anom = detector.detect(anom_env, history)
    assert res_anom.is_anomaly is True
    assert res_anom.severity == "HIGH"
    assert res_anom.normalized_score > 0.8
    assert res_anom.detector_meta.detector_name == "RollingRobustZScore"


def test_isolation_forest_detector_scoring_contract():
    detector = IsolationForestDetector(threshold=0.65, warmup_period=10)
    now = datetime.now(timezone.utc)

    history = [20.0 + (i % 3) * 0.5 for i in range(20)]
    detector.fit_baseline(history)

    # Normal value
    env_norm = CanonicalTelemetryEnvelope(
        schema_version="1.0.0",
        timestamp=now,
        asset_id="COMPRESSOR-01",
        sensor_id="SENS-TMP-01",
        metric="bearing_temperature",
        value=20.5,
        unit="°C",
        quality=QualityStatus.GOOD,
    )
    res_norm = detector.detect(env_norm, history)
    assert res_norm.is_anomaly is False

    # Anomalous value
    env_anom = CanonicalTelemetryEnvelope(
        schema_version="1.0.0",
        timestamp=now,
        asset_id="COMPRESSOR-01",
        sensor_id="SENS-TMP-01",
        metric="bearing_temperature",
        value=95.0,
        unit="°C",
        quality=QualityStatus.GOOD,
    )
    res_anom = detector.detect(env_anom, history)
    assert res_anom.normalized_score >= 0.0
    assert res_anom.normalized_score <= 1.0
    assert "not probability" in res_anom.details["note"]


def test_trigger_policy_consecutive_points_and_cooldown():
    cfg = TriggerPolicyConfig(threshold=3.0, consecutive_points=2, cooldown_seconds=60)
    manager = TriggerPolicyManager(config=cfg)

    detector = RollingRobustZScoreDetector(threshold=3.0, warmup_period=3)
    now = datetime.now(timezone.utc)
    history = [10.0, 10.1, 10.0, 10.2]

    env_anom = CanonicalTelemetryEnvelope(
        schema_version="1.0.0",
        timestamp=now,
        asset_id="FAN-01",
        sensor_id="SENS-01",
        metric="vibration",
        value=30.0,
        unit="mm/s",
        quality=QualityStatus.GOOD,
    )

    det1 = detector.detect(env_anom, history)
    # First single anomaly reading should NOT trigger event due to consecutive_points=2 requirement
    res1 = manager.evaluate(det1)
    assert res1 is None

    # Second consecutive anomaly reading SHOULD trigger event
    det2 = detector.detect(env_anom, history)
    res2 = manager.evaluate(det2)
    assert res2 is not None
    assert res2.asset_id == "FAN-01"

    # Immediate third anomaly reading should be suppressed by Cooldown (60s)
    det3 = detector.detect(env_anom, history)
    res3 = manager.evaluate(det3)
    assert res3 is None


def test_composite_multi_signal_detector():
    composite_detector = CompositeMultiSignalDetector(window_seconds=60)
    now = datetime.now(timezone.utc)
    detector = RollingRobustZScoreDetector(threshold=3.0, warmup_period=2)
    history = [10.0, 10.0]

    # Signal 1: Vibration Anomaly
    env_vib = CanonicalTelemetryEnvelope(
        schema_version="1.0.0",
        timestamp=now,
        asset_id="MOTOR-02",
        sensor_id="SENS-VIB",
        metric="vibration_rms",
        value=50.0,
        unit="mm/s",
        quality=QualityStatus.GOOD,
    )
    det_vib = detector.detect(env_vib, history)
    comp1 = composite_detector.process_detection(det_vib)
    assert comp1 is None  # Single signal, no composite event yet

    # Signal 2: Temperature Anomaly on same asset within window
    env_tmp = CanonicalTelemetryEnvelope(
        schema_version="1.0.0",
        timestamp=now,
        asset_id="MOTOR-02",
        sensor_id="SENS-TMP",
        metric="bearing_temperature",
        value=110.0,
        unit="°C",
        quality=QualityStatus.GOOD,
    )
    det_tmp = detector.detect(env_tmp, history)
    comp2 = composite_detector.process_detection(det_tmp)
    assert comp2 is not None
    assert comp2.asset_id == "MOTOR-02"
    assert len(comp2.metrics_affected) == 2
    assert "bearing_temperature" in comp2.metrics_affected
    assert "vibration_rms" in comp2.metrics_affected


@pytest.mark.parametrize(
    "scenario_type",
    [
        "gradual_vibration_degradation",
        "temperature_drift",
        "current_increase",
        "sudden_spike",
        "multi_signal_correlated_anomaly",
        "cascading_zone_disturbance",
        "recurring_anomaly",
    ],
)
def test_synthetic_scenarios_evaluation(scenario_type):
    sim = DeterministicPlantSimulator(seed=42)
    pipeline = DeterministicAnomalyEnginePipeline()
    pipeline.trigger_policy.config.consecutive_points = 1
    pipeline.trigger_policy.config.cooldown_seconds = 0

    target_asset = "COMPRESSOR-01"
    sim.inject_scenario(scenario_type=scenario_type, target_asset=target_asset, duration_steps=30)

    anomalies_detected = 0
    now = datetime.now(timezone.utc)

    for i in range(25):
        ts = now
        pts = sim.step_entire_plant(timestamp=ts)

        for pt in pts:
            env = CanonicalTelemetryEnvelope(
                schema_version="1.0.0",
                timestamp=pt.timestamp,
                asset_id=pt.asset_id,
                sensor_id=pt.sensor_id,
                metric=pt.metric_name,
                value=pt.value,
                unit=pt.unit,
                quality=QualityStatus.GOOD,
            )
            trig, comp = pipeline.process_envelope(env)
            if trig or comp:
                anomalies_detected += 1

    assert anomalies_detected > 0, f"Anomaly engine failed to detect injected scenario {scenario_type}"
