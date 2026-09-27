from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from packages.schemas.canonical import (
    AnomalyEventSchema,
    DataQualitySchema,
    EvidenceSourceSchema,
    MetricEvidenceSchema,
    StructuredEvidenceObjectSchema,
    UserRole,
    UserSchema,
)


def test_valid_seo_schema_creation():
    now = datetime.now(timezone.utc)
    metric_ev = MetricEvidenceSchema(
        current=7.42,
        baseline=1.85,
        delta_absolute=5.57,
        delta_percent=301.08,
        standard_deviation=0.08,
        z_score=4.82,
        unit="mm/s",
        timestamp=now,
    )

    seo = StructuredEvidenceObjectSchema(
        schema_version="1.0.0",
        event_id="EVT-1001",
        timestamp=now,
        asset_id="PUMP-101",
        plant_zone="ZONE-BAY4",
        observed_metrics={"vibration_rms": metric_ev},
        derived_metrics={"vibration_rate_of_change": 5.57},
        anomaly_score=0.92,  # Bounded [0.0, 1.0]
        is_calibrated=False,
        detected_pattern="BEARING_DEGRADATION",
        detector_version="1.0.0",
        evidence_sources=[EvidenceSourceSchema(source_type="telemetry", source_id="TEL-001", timestamp=now)],
        data_quality=DataQualitySchema(completeness=1.0, confidence=0.95),
    )

    assert seo.schema_version == "1.0.0"
    assert seo.anomaly_score == 0.92
    assert seo.observed_metrics["vibration_rms"].delta_absolute == 5.57


def test_seo_rejects_unbounded_anomaly_score():
    now = datetime.now(timezone.utc)
    metric_ev = MetricEvidenceSchema(
        current=7.42, baseline=1.85, delta_absolute=5.57, delta_percent=301.08, unit="mm/s", timestamp=now
    )

    # Anomaly score > 1.0 must be rejected!
    with pytest.raises(ValidationError) as exc_info:
        StructuredEvidenceObjectSchema(
            schema_version="1.0.0",
            event_id="EVT-1002",
            timestamp=now,
            asset_id="PUMP-101",
            plant_zone="ZONE-BAY4",
            observed_metrics={"vibration_rms": metric_ev},
            anomaly_score=4.82,  # Invalid: must be <= 1.0
            detected_pattern="BEARING_DEGRADATION",
        )
    assert "anomaly_score" in str(exc_info.value)

    # Anomaly score < 0.0 must be rejected!
    with pytest.raises(ValidationError):
        StructuredEvidenceObjectSchema(
            schema_version="1.0.0",
            event_id="EVT-1003",
            timestamp=now,
            asset_id="PUMP-101",
            plant_zone="ZONE-BAY4",
            observed_metrics={"vibration_rms": metric_ev},
            anomaly_score=-0.5,  # Invalid: must be >= 0.0
            detected_pattern="BEARING_DEGRADATION",
        )


def test_seo_rejects_invalid_id_pattern():
    now = datetime.now(timezone.utc)
    metric_ev = MetricEvidenceSchema(
        current=7.42, baseline=1.85, delta_absolute=5.57, delta_percent=301.08, unit="mm/s", timestamp=now
    )
    with pytest.raises(ValidationError):
        StructuredEvidenceObjectSchema(
            schema_version="1.0.0",
            event_id="EVT INVALID ID WITH SPACES!#$%",  # Malformed ID
            timestamp=now,
            asset_id="PUMP-101",
            plant_zone="ZONE-BAY4",
            observed_metrics={"vibration_rms": metric_ev},
            anomaly_score=0.85,
            detected_pattern="BEARING_DEGRADATION",
        )


def test_anomaly_event_score_bounds():
    now = datetime.now(timezone.utc)
    # Valid anomaly score
    ev = AnomalyEventSchema(
        event_id="EVT-2001",
        asset_id="PUMP-101",
        timestamp=now,
        metric_name="vibration_rms",
        anomaly_score=0.95,
        algorithm="RollingZScore",
        threshold=3.0,
        severity="HIGH",
    )
    assert ev.anomaly_score == 0.95

    # Unbounded score rejected
    with pytest.raises(ValidationError):
        AnomalyEventSchema(
            event_id="EVT-2002",
            asset_id="PUMP-101",
            timestamp=now,
            metric_name="vibration_rms",
            anomaly_score=3.5,  # Invalid score
            algorithm="RollingZScore",
            threshold=3.0,
            severity="HIGH",
        )


def test_user_role_validation():
    # Invalid role rejected
    with pytest.raises(ValidationError):
        UserSchema(
            user_id="USR-101",
            username="test_user",
            role="SUPERADMIN",  # Invalid role
        )

    # Valid role accepted
    u = UserSchema(user_id="USR-101", username="test_user", role=UserRole.OPERATOR)
    assert u.role == UserRole.OPERATOR
