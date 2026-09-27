import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any
from pydantic import BaseModel, Field
from backend.app.analytics.detector import AnomalyResult

class TelemetryMetricSummary(BaseModel):
    metric_name: str
    unit: str
    current_value: float
    mean: float
    std_dev: float
    min_value: float
    max_value: float
    delta_from_baseline: float

class SEOModel(BaseModel):
    evidence_id: str
    version: str = "1.0.0"
    anomaly_id: str
    equipment_id: str
    timestamp: datetime
    timeframe_start: datetime
    timeframe_end: datetime
    telemetry_snapshot: Dict[str, TelemetryMetricSummary]
    anomaly_metrics: Dict[str, Any]
    candidate_rules: List[Dict[str, Any]]
    system_status: Dict[str, Any]
    derived_metrics: Dict[str, Any]

class SEOBuilder:
    """Builds standardized, immutable, versioned Structured Evidence Objects (SEO)."""

    @staticmethod
    def build(
        anomaly: AnomalyResult,
        equipment_info: Dict[str, Any],
        historical_telemetry: List[Dict[str, Any]],
        candidate_rules: List[Dict[str, Any]],
        window_minutes: int = 30
    ) -> SEOModel:
        now = anomaly.timestamp
        start_time = now - timedelta(minutes=window_minutes)

        snapshot: Dict[str, TelemetryMetricSummary] = {}
        # Group historical telemetry by metric_name
        by_metric: Dict[str, List[float]] = {}
        units: Dict[str, str] = {}

        for item in historical_telemetry:
            m_name = item.get("metric_name", "unknown")
            val = float(item.get("value", 0.0))
            by_metric.setdefault(m_name, []).append(val)
            units[m_name] = item.get("unit", "")

        derived_metrics: Dict[str, Any] = {}

        for m_name, vals in by_metric.items():
            if not vals:
                continue
            curr = vals[-1]
            mean_v = float(sum(vals) / len(vals))
            std_v = float((sum((x - mean_v) ** 2 for x in vals) / len(vals)) ** 0.5)
            min_v = min(vals)
            max_v = max(vals)
            delta = curr - mean_v

            snapshot[m_name] = TelemetryMetricSummary(
                metric_name=m_name,
                unit=units.get(m_name, ""),
                current_value=round(curr, 3),
                mean=round(mean_v, 3),
                std_dev=round(std_v, 3),
                min_value=round(min_v, 3),
                max_value=round(max_v, 3),
                delta_from_baseline=round(delta, 3)
            )

            # Compute derived trend indicators
            if len(vals) >= 2:
                derived_metrics[f"{m_name}_rate_of_change"] = round(vals[-1] - vals[0], 3)

        return SEOModel(
            evidence_id=f"SEO-{uuid.uuid4().hex[:8].upper()}",
            version="1.0.0",
            anomaly_id=anomaly.anomaly_id,
            equipment_id=anomaly.equipment_id,
            timestamp=now,
            timeframe_start=start_time,
            timeframe_end=now,
            telemetry_snapshot=snapshot,
            anomaly_metrics={
                "anomaly_score": anomaly.anomaly_score,
                "is_calibrated": anomaly.is_calibrated,
                "algorithm": anomaly.algorithm,
                "threshold": anomaly.threshold,
                "severity": anomaly.severity,
                "metric_name": anomaly.metric_name,
                "details": anomaly.details
            },
            candidate_rules=candidate_rules,
            system_status={
                "equipment_name": equipment_info.get("name", "Unknown Asset"),
                "asset_type": equipment_info.get("asset_type", "Unknown Type"),
                "location": equipment_info.get("location", "Unknown Location"),
                "operational_status": equipment_info.get("status", "OPERATIONAL"),
            },
            derived_metrics=derived_metrics
        )
