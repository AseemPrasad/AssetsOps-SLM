import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from pydantic import BaseModel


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
    @staticmethod
    def build(
        anomaly: Any,
        equipment_info: Dict[str, Any],
        historical_telemetry: List[Dict[str, Any]],
        candidate_rules: List[Dict[str, Any]],
        window_minutes: int = 30,
    ) -> SEOModel:
        now = anomaly.timestamp if hasattr(anomaly, "timestamp") else datetime.now(timezone.utc)
        start_time = now - timedelta(minutes=window_minutes)

        snapshot: Dict[str, TelemetryMetricSummary] = {}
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
                delta_from_baseline=round(delta, 3),
            )

            if len(vals) >= 2:
                derived_metrics[f"{m_name}_rate_of_change"] = round(vals[-1] - vals[0], 3)

        anom_id = getattr(anomaly, "anomaly_id", f"ANOM-{uuid.uuid4().hex[:8].upper()}")
        eq_id = getattr(anomaly, "equipment_id", "PUMP-101")

        return SEOModel(
            evidence_id=f"SEO-{uuid.uuid4().hex[:8].upper()}",
            version="1.0.0",
            anomaly_id=anom_id,
            equipment_id=eq_id,
            timestamp=now,
            timeframe_start=start_time,
            timeframe_end=now,
            telemetry_snapshot=snapshot,
            anomaly_metrics={
                "anomaly_score": getattr(anomaly, "anomaly_score", 0.0),
                "is_calibrated": getattr(anomaly, "is_calibrated", False),
                "algorithm": getattr(anomaly, "algorithm", "RollingZScore"),
                "threshold": getattr(anomaly, "threshold", 3.0),
                "severity": getattr(anomaly, "severity", "MEDIUM"),
                "metric_name": getattr(anomaly, "metric_name", "unknown"),
            },
            candidate_rules=candidate_rules,
            system_status={
                "equipment_name": equipment_info.get("name", "Unknown Asset"),
                "asset_type": equipment_info.get("asset_type", "Unknown Type"),
                "location": equipment_info.get("location", "Unknown Location"),
                "operational_status": equipment_info.get("status", "OPERATIONAL"),
            },
            derived_metrics=derived_metrics,
        )
