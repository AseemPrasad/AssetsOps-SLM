import uuid
from datetime import datetime, timezone

import pytest

from apps.anomaly_engine.detectors import AnomalyDetectorMetadata, SingleAnomalyDetection
from apps.evidence.builder import SEOAdapterRegistry, SEOBuilder
from apps.evidence.bus import EvidenceBusService
from database.connection import AsyncSessionLocal, init_db
from models.db import Asset, Plant, PlantZone
from packages.schemas.canonical import QualityStatus


def test_seo_builder_deterministic_hash_and_schema_validation():
    now = datetime.now(timezone.utc)
    meta = AnomalyDetectorMetadata(
        detector_name="RollingRobustZScore",
        detector_version="1.0.0",
        config_version="1.0.0",
        features_used=["vibration_rms"],
        baseline_period_steps=50,
        threshold=3.0,
    )
    detection = SingleAnomalyDetection(
        anomaly_id=f"ANOM-{uuid.uuid4().hex[:8]}",
        asset_id="PUMP-101",
        sensor_id="SENS-01",
        timestamp=now,
        metric="vibration_rms",
        value=7.42,
        raw_anomaly_score=4.82,
        normalized_score=0.92,
        is_anomaly=True,
        severity="HIGH",
        quality=QualityStatus.GOOD,
        detector_meta=meta,
        details={"unit": "mm/s"},
    )

    # 1. Build SEO
    seo1 = SEOBuilder.build_from_single_detection(detection, plant_zone="ZONE-BAY4")
    assert seo1.schema_version == "1.0.0"
    assert seo1.asset_id == "PUMP-101"
    assert seo1.anomaly_score == 0.92

    # 2. Deterministic Hash Verification
    dict1 = seo1.model_dump(mode="json")
    dict2 = seo1.model_dump(mode="json")

    hash1 = SEOBuilder.calculate_integrity_hash(dict1)
    hash2 = SEOBuilder.calculate_integrity_hash(dict2)
    assert hash1 == hash2


def test_seo_adapter_registry_versions_and_unsupported_error():
    now = datetime.now(timezone.utc).isoformat()
    base_raw = {
        "event_id": "EVT-TEST-01",
        "timestamp": now,
        "asset_id": "PUMP-101",
        "plant_zone": "ZONE-BAY4",
        "observed_metrics": {
            "vibration_rms": {
                "current": 5.0,
                "baseline": 1.8,
                "delta_absolute": 3.2,
                "delta_percent": 177.7,
                "unit": "mm/s",
                "timestamp": now,
            }
        },
        "derived_metrics": {},
        "anomaly_score": 0.85,
        "is_calibrated": False,
        "detected_pattern": "VIBRATION_ANOMALY",
        "detector_version": "1.0.0",
        "evidence_sources": [],
        "data_quality": {"completeness": 1.0, "freshness_seconds": 0.0, "sensor_health_score": 1.0, "confidence": 1.0},
        "historical_references": [],
    }

    # Test v1.0.0 normalization
    raw_v10 = dict(base_raw, schema_version="1.0.0")
    seo_v10 = SEOAdapterRegistry.normalize_to_canonical(raw_v10)
    assert seo_v10.schema_version == "1.0.0"

    # Test v1.1.0 migration
    raw_v11 = dict(base_raw, schema_version="1.1.0")
    seo_v11 = SEOAdapterRegistry.normalize_to_canonical(raw_v11)
    assert seo_v11.schema_version == "1.0.0"

    # Test unsupported version clean failure
    raw_v99 = dict(base_raw, schema_version="99.0.0")
    with pytest.raises(ValueError, match="Unsupported SEO schema version"):
        SEOAdapterRegistry.normalize_to_canonical(raw_v99)


@pytest.mark.asyncio
async def test_evidence_bus_publish_and_resolve():
    await init_db()
    uid = uuid.uuid4().hex[:8]

    # Seed plant asset
    async with AsyncSessionLocal() as session:
        pl = Plant(plant_id=f"P-{uid}", name="Test Plant", location="Zone 1")
        pz = PlantZone(zone_id=f"Z-{uid}", plant_id=f"P-{uid}", name="Zone 1")
        ast = Asset(asset_id=f"AST-{uid}", zone_id=f"Z-{uid}", name="Test Pump", asset_type="Pump")
        session.add_all([pl, pz, ast])
        await session.commit()

    meta = AnomalyDetectorMetadata(
        detector_name="RollingRobustZScore",
        detector_version="1.0.0",
        config_version="1.0.0",
        features_used=["vibration_rms"],
        baseline_period_steps=50,
        threshold=3.0,
    )
    detection = SingleAnomalyDetection(
        anomaly_id=f"EVT-BUS-{uid}",
        asset_id=f"AST-{uid}",
        sensor_id="SENS-01",
        timestamp=datetime.now(timezone.utc),
        metric="vibration_rms",
        value=8.1,
        raw_anomaly_score=5.1,
        normalized_score=0.95,
        is_anomaly=True,
        severity="HIGH",
        quality=QualityStatus.GOOD,
        detector_meta=meta,
        details={"unit": "mm/s"},
    )

    seo = SEOBuilder.build_from_single_detection(detection, plant_zone=f"Z-{uid}")

    async with AsyncSessionLocal() as session:
        db_record = await EvidenceBusService.publish_seo(session, seo)
        assert db_record.event_id == f"EVT-BUS-{uid}"

        # Retrieve SEO
        retrieved_seo = await EvidenceBusService.get_seo_by_event_id(session, f"EVT-BUS-{uid}")
        assert retrieved_seo is not None
        assert retrieved_seo.asset_id == f"AST-{uid}"

        # Resolve evidence references
        resolved = await EvidenceBusService.resolve_evidence_references(session, retrieved_seo)
        assert resolved["asset_metadata"]["name"] == "Test Pump"
