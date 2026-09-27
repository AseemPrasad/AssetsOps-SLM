from apps.anomaly_engine.detector import DeterministicAnomalyDetector
from packages.audit.audit_logger import AuditLogger


def test_zscore_detector_unit():
    detector = DeterministicAnomalyDetector()
    res = detector.detect_zscore_anomaly(
        equipment_id="PUMP-101",
        metric_name="vibration_rms",
        current_value=7.5,
        historical_values=[1.8, 1.82, 1.81, 1.79, 1.85],
    )
    assert res.is_anomaly is True
    assert res.severity == "HIGH"
    assert res.is_calibrated is False


def test_audit_hash_chain_unit():
    logger = AuditLogger()
    h = logger.calculate_hash(
        prev_hash="0" * 64,
        timestamp_str="2026-09-27T12:00:00Z",
        actor_id="usr-1",
        actor_role="OPERATOR",
        action="TEST",
        resource="res-1",
        request_payload={"a": 1},
        result_status="SUCCESS",
        result_payload={"b": 2},
    )
    assert len(h) == 64
