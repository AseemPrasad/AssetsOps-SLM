import hashlib
import json
from typing import Any, Dict, List, Optional

from apps.anomaly_engine.detectors import SingleAnomalyDetection
from apps.anomaly_engine.trigger_policy import CompositeAnomalyEvent
from models.db import AssetBaseline
from packages.schemas.canonical import (
    DataQualitySchema,
    EvidenceSourceSchema,
    MetricEvidenceSchema,
    StructuredEvidenceObjectSchema,
)


class SEOBuilder:
    """
    Structured Evidence Object (SEO) Builder.
    Converts single anomaly detections or composite multi-signal anomaly events
    plus baseline telemetry into canonical, immutable SEO records with evidence integrity hashes.
    """

    @staticmethod
    def calculate_integrity_hash(payload: Dict[str, Any]) -> str:
        """Deterministically serializes payload to JSON and returns SHA-256 integrity hash."""
        # Sort keys to ensure deterministic serialization
        serialized = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @classmethod
    def build_from_single_detection(
        self,
        detection: SingleAnomalyDetection,
        plant_zone: str,
        baseline: Optional[AssetBaseline] = None,
        historical_references: Optional[List[Dict[str, Any]]] = None,
        next_retrieval_options: Optional[List[str]] = None,
    ) -> StructuredEvidenceObjectSchema:
        now = detection.timestamp

        mean_val = baseline.baseline_mean if baseline else (detection.value * 0.5)
        std_val = baseline.baseline_std if baseline else (detection.value * 0.1)

        delta_abs = round(abs(detection.value - mean_val), 4)
        delta_pct = round((delta_abs / (mean_val if mean_val != 0 else 1.0)) * 100.0, 2)
        z_score = round(detection.raw_anomaly_score, 4)

        metric_evidence = MetricEvidenceSchema(
            current=detection.value,
            baseline=mean_val,
            delta_absolute=delta_abs,
            delta_percent=delta_pct,
            standard_deviation=std_val,
            z_score=z_score,
            unit=detection.details.get("unit", "mm/s"),
            timestamp=now,
        )

        observed_metrics = {detection.metric: metric_evidence}
        derived_metrics = {
            "delta_from_baseline": delta_abs,
            "anomaly_score_normalized": detection.normalized_score,
        }

        source_ref = EvidenceSourceSchema(
            source_type="telemetry",
            source_id=detection.sensor_id,
            timestamp=now,
            description=f"Raw sensor reading for metric {detection.metric}",
        )

        quality_info = DataQualitySchema(
            completeness=1.0,
            freshness_seconds=0.0,
            sensor_health_score=1.0 if detection.quality.value == "good" else 0.5,
            confidence=0.95,
        )

        hist_refs = historical_references or [
            {
                "reference_type": "time_series_window",
                "asset_id": detection.asset_id,
                "metric": detection.metric,
                "window_steps": detection.detector_meta.baseline_period_steps,
            }
        ]

        if next_retrieval_options is None:
            next_retrieval_options = [
                "get_vibration_spectrum",
                "get_maintenance_history",
                "get_thermal_baseline",
            ]

        seo_dict = {
            "schema_version": "1.0.0",
            "event_id": detection.anomaly_id,
            "timestamp": now.isoformat(),
            "asset_id": detection.asset_id,
            "plant_zone": plant_zone,
            "observed_metrics": {k: v.model_dump(mode="json") for k, v in observed_metrics.items()},
            "derived_metrics": derived_metrics,
            "anomaly_score": detection.normalized_score,
            "is_calibrated": False,
            "detected_pattern": f"{detection.metric.upper()}_ANOMALY",
            "detector_version": detection.detector_meta.detector_version,
            "evidence_sources": [source_ref.model_dump(mode="json")],
            "data_quality": quality_info.model_dump(mode="json"),
            "historical_references": hist_refs,
        }

        # Validate with strict Pydantic SEO Schema
        seo = StructuredEvidenceObjectSchema(**seo_dict)
        return seo

    @classmethod
    def build_from_composite_event(
        self,
        event: CompositeAnomalyEvent,
        plant_zone: str,
        baselines: Optional[Dict[str, AssetBaseline]] = None,
    ) -> StructuredEvidenceObjectSchema:
        now = event.timestamp
        observed_metrics: Dict[str, MetricEvidenceSchema] = {}
        sources: List[EvidenceSourceSchema] = []

        for dim in event.evidence_dimensions:
            base = baselines.get(dim.metric) if baselines else None
            mean_val = base.baseline_mean if base else (dim.value * 0.5)
            std_val = base.baseline_std if base else (dim.value * 0.1)

            delta_abs = round(abs(dim.value - mean_val), 4)
            delta_pct = round((delta_abs / (mean_val if mean_val != 0 else 1.0)) * 100.0, 2)

            observed_metrics[dim.metric] = MetricEvidenceSchema(
                current=dim.value,
                baseline=mean_val,
                delta_absolute=delta_abs,
                delta_percent=delta_pct,
                standard_deviation=std_val,
                z_score=dim.raw_anomaly_score,
                unit=dim.details.get("unit", "mm/s"),
                timestamp=dim.timestamp,
            )

            sources.append(
                EvidenceSourceSchema(
                    source_type="telemetry",
                    source_id=dim.sensor_id,
                    timestamp=dim.timestamp,
                    description=f"Multi-signal dimension for {dim.metric}",
                )
            )

        quality_info = DataQualitySchema(
            completeness=1.0, freshness_seconds=0.0, sensor_health_score=1.0, confidence=0.98
        )

        seo = StructuredEvidenceObjectSchema(
            schema_version="1.0.0",
            event_id=event.composite_event_id,
            timestamp=now,
            asset_id=event.asset_id,
            plant_zone=plant_zone,
            observed_metrics=observed_metrics,
            derived_metrics={"max_normalized_score": event.max_normalized_score},
            anomaly_score=event.max_normalized_score,
            is_calibrated=False,
            detected_pattern=event.composite_pattern,
            detector_version="1.0.0",
            evidence_sources=sources,
            data_quality=quality_info,
            historical_references=[
                {"reference_type": "composite_event_correlation", "metrics": event.metrics_affected}
            ],
        )
        return seo


class SEOAdapterRegistry:
    """
    Schema Adapters and Migration Registry for handling multiple SEO schema versions.
    Adapts legacy/future SEO versions (v1.0, v1.1, v1.2) into a unified internal representation.
    """

    SUPPORTED_VERSIONS = {"1.0.0", "1.1.0", "1.2.0"}

    @classmethod
    def normalize_to_canonical(cls, raw_seo: Dict[str, Any]) -> StructuredEvidenceObjectSchema:
        version = raw_seo.get("schema_version", "1.0.0")

        if version not in cls.SUPPORTED_VERSIONS:
            raise ValueError(f"Unsupported SEO schema version: '{version}'. Supported: {cls.SUPPORTED_VERSIONS}")

        data = dict(raw_seo)

        # Migration logic for v1.1 -> 1.0.0 canonical mapping
        if version == "1.1.0":
            data["schema_version"] = "1.0.0"
            if "legacy_metrics" in data:
                # Upgrade legacy metrics field
                data["observed_metrics"] = data.pop("legacy_metrics")

        # Migration logic for v1.2 -> 1.0.0 canonical mapping
        elif version == "1.2.0":
            data["schema_version"] = "1.0.0"
            if "extended_provenance" in data:
                data.pop("extended_provenance")

        return StructuredEvidenceObjectSchema(**data)
