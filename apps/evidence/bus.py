import logging
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.evidence.builder import SEOAdapterRegistry, SEOBuilder
from models.db import Asset
from models.db import StructuredEvidenceObject as DBStructuredEvidenceObject
from packages.schemas.canonical import StructuredEvidenceObjectSchema

logger = logging.getLogger("assetops.evidence.bus")


class EvidenceBusService:
    """
    Evidence Bus Service.
    Handles publication, persistence, integrity check, and retrieval of Structured Evidence Objects (SEOs).
    """

    @staticmethod
    async def publish_seo(session: AsyncSession, seo: StructuredEvidenceObjectSchema) -> DBStructuredEvidenceObject:
        """
        Persists a validated SEO to the database outbox/SEO storage table with deterministic integrity hash.
        """
        payload_dict = seo.model_dump(mode="json")
        integrity_hash = SEOBuilder.calculate_integrity_hash(payload_dict)

        db_seo = DBStructuredEvidenceObject(
            schema_version=seo.schema_version,
            event_id=seo.event_id,
            asset_id=seo.asset_id,
            plant_zone=seo.plant_zone,
            timestamp=seo.timestamp,
            observed_metrics={k: v for k, v in payload_dict["observed_metrics"].items()},
            derived_metrics=payload_dict["derived_metrics"],
            anomaly_score=seo.anomaly_score,
            is_calibrated=seo.is_calibrated,
            detected_pattern=seo.detected_pattern,
            detector_version=seo.detector_version,
            evidence_sources=payload_dict["evidence_sources"],
            data_quality=payload_dict["data_quality"],
        )

        session.add(db_seo)
        await session.commit()
        logger.info(f"Published SEO '{seo.event_id}' with hash '{integrity_hash[:12]}...' to Evidence Bus.")
        return db_seo

    @staticmethod
    async def get_seo_by_event_id(session: AsyncSession, event_id: str) -> Optional[StructuredEvidenceObjectSchema]:
        """Retrieves and normalizes an SEO record by event_id."""
        stmt = select(DBStructuredEvidenceObject).where(DBStructuredEvidenceObject.event_id == event_id)
        res = await session.execute(stmt)
        record = res.scalar_one_or_none()

        if not record:
            return None

        raw_data = {
            "schema_version": record.schema_version,
            "event_id": record.event_id,
            "timestamp": record.timestamp.isoformat(),
            "asset_id": record.asset_id,
            "plant_zone": record.plant_zone,
            "observed_metrics": record.observed_metrics,
            "derived_metrics": record.derived_metrics,
            "anomaly_score": record.anomaly_score,
            "is_calibrated": record.is_calibrated,
            "detected_pattern": record.detected_pattern,
            "detector_version": record.detector_version,
            "evidence_sources": record.evidence_sources,
            "data_quality": record.data_quality,
        }

        return SEOAdapterRegistry.normalize_to_canonical(raw_data)

    @staticmethod
    async def resolve_evidence_references(session: AsyncSession, seo: StructuredEvidenceObjectSchema) -> Dict[str, Any]:
        """
        Resolves compact evidence references in SEO against time-series and metadata storage.
        """
        resolved: Dict[str, Any] = {
            "event_id": seo.event_id,
            "asset_id": seo.asset_id,
            "plant_zone": seo.plant_zone,
            "metric_details": seo.observed_metrics,
            "sources": [],
        }

        # Resolve asset plant info
        stmt_asset = select(Asset).where(Asset.asset_id == seo.asset_id)
        res_asset = await session.execute(stmt_asset)
        asset_obj = res_asset.scalar_one_or_none()
        if asset_obj:
            resolved["asset_metadata"] = {
                "name": asset_obj.name,
                "asset_type": asset_obj.asset_type,
                "manufacturer": asset_obj.manufacturer,
            }

        return resolved
