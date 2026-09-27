import pytest

from apps.anomaly_engine.detector import DeterministicAnomalyDetector
from apps.simulator.telemetry_simulator import IndustrialTelemetrySimulator
from packages.schemas.seo import SEOBuilder


@pytest.mark.asyncio
async def test_full_pipeline_e2e():
    sim = IndustrialTelemetrySimulator(seed=42)
    sim.set_anomaly("PUMP-101", "BEARING_DEGRADATION")
    for _ in range(5):
        pts = sim.generate_step("PUMP-101")

    vib_pt = next(p for p in pts if p.metric_name == "vibration_rms")
    detector = DeterministicAnomalyDetector()
    anom = detector.detect_zscore_anomaly("PUMP-101", "vibration_rms", vib_pt.value, [1.8] * 10)

    seo = SEOBuilder.build(
        anomaly=anom,
        equipment_info={"name": "Centrifugal Water Pump PUMP-101", "asset_type": "Pump", "location": "Bay 1"},
        historical_telemetry=[{"metric_name": "vibration_rms", "value": vib_pt.value, "unit": "mm/s"}],
        candidate_rules=[{"rule_id": "ISO-10816", "status": "ALERT"}],
    )

    assert seo.evidence_id.startswith("SEO-")
    assert seo.anomaly_metrics["anomaly_score"] == anom.anomaly_score
