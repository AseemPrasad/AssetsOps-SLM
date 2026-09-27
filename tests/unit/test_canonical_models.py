from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from database.connection import AsyncSessionLocal, init_db
from models.db import AnomalyEvent, StructuredEvidenceObject


@pytest.mark.asyncio
async def test_database_migrations_and_constraints():
    # 1. Run migrations from empty state
    await init_db()

    async with AsyncSessionLocal() as session:
        # 2. Valid AnomalyEvent insertion with bounded score
        anom = AnomalyEvent(
            event_id="EVT-DB-100",
            asset_id="PUMP-101",
            timestamp=datetime.now(timezone.utc),
            metric_name="vibration_rms",
            anomaly_score=0.85,  # Valid [0.0, 1.0]
            algorithm="RollingZScore",
            threshold=3.0,
            severity="HIGH",
        )
        session.add(anom)

        # 3. Valid SEO insertion
        seo = StructuredEvidenceObject(
            schema_version="1.0.0",
            event_id="EVT-DB-100",
            asset_id="PUMP-101",
            plant_zone="ZONE-BAY4",
            timestamp=datetime.now(timezone.utc),
            observed_metrics={"vibration": {"current": 7.42}},
            derived_metrics={"rate_of_change": 5.57},
            anomaly_score=0.85,
            is_calibrated=False,
            detected_pattern="BEARING_DEGRADATION",
            detector_version="1.0.0",
            evidence_sources=[{"source_type": "telemetry", "source_id": "T1"}],
            data_quality={"completeness": 1.0},
        )
        session.add(seo)
        await session.commit()

        assert seo.schema_version == "1.0.0"


@pytest.mark.asyncio
async def test_db_check_constraint_anomaly_score():
    await init_db()
    async with AsyncSessionLocal() as session:
        # Invalid anomaly score > 1.0 violating CheckConstraint
        bad_anom = AnomalyEvent(
            event_id="EVT-DB-999",
            asset_id="PUMP-101",
            timestamp=datetime.now(timezone.utc),
            metric_name="vibration_rms",
            anomaly_score=4.82,  # Violates check constraint
            algorithm="RollingZScore",
            threshold=3.0,
            severity="HIGH",
        )
        session.add(bad_anom)
        with pytest.raises(IntegrityError):
            await session.commit()
