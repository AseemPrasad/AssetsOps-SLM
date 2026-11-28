import pytest
from apps.anomaly_engine.dsp import VibrationSignalProcessor, SpectralFeatures
from apps.ingestion.protocols import get_protocol_adapter, ProductionModbusTCPClientAdapter
from packages.config import ProtocolAccessDeniedError
from packages.slm_runtime.grounding import NumericalGroundingVerifier
from packages.schemas.seo import SEOModel


def test_vibration_signal_processor_dsp():
    # Generate synthetic 50 Hz sine wave with high vibration amplitude (unbalance)
    import numpy as np

    fs = 1000.0
    t = np.linspace(0, 1.0, int(fs), endpoint=False)
    # 5.5 mm/s amplitude sine wave at 50 Hz -> Should land in ISO Zone C
    wave = list(5.5 * np.sin(2 * np.pi * 50.0 * t))

    features = VibrationSignalProcessor.compute_spectral_features(wave, sampling_rate_hz=fs)

    assert isinstance(features, SpectralFeatures)
    assert features.iso_severity_zone in ("ZONE_B", "ZONE_C")
    assert 48.0 <= features.dominant_frequency_hz <= 52.0
    assert features.crest_factor > 1.0


def test_production_protocol_adapters_and_security_boundary():
    # Production adapter must strictly raise ProtocolAccessDeniedError on any write attempt
    adapter = get_protocol_adapter(protocol="modbus", mode="production", host="127.0.0.1", port=502)
    assert isinstance(adapter, ProductionModbusTCPClientAdapter)

    with pytest.raises(ProtocolAccessDeniedError):
        adapter.write_register(100, 42.0)

    with pytest.raises(ProtocolAccessDeniedError):
        adapter.set_value("NODE_1", 10.0)

    with pytest.raises(ProtocolAccessDeniedError):
        adapter.set_equipment_state("PUMP-101", "TRIPPED")


def test_numerical_grounding_verifier():
    text_grounded = "Observed vibration is 7.4 mm/s with baseline mean of 1.8 mm/s and anomaly score 0.85."

    # Mock tool results containing the numbers
    tool_results = [
        {"result": [{"current_value": 7.42, "baseline_mean": 1.85, "score": 0.85}]}
    ]

    report = NumericalGroundingVerifier.verify(text_grounded, seo=None, tool_results=tool_results)
    assert report.is_grounded is True
    assert report.grounding_ratio >= 0.70

    # Unbacked hallucinated numbers
    text_hallucinated = "The temperature jumped to 999.0 °C and pressure hit 888.0 bar."
    report_bad = NumericalGroundingVerifier.verify(text_hallucinated, seo=None, tool_results=tool_results)
    assert report_bad.is_grounded is False
    assert len(report_bad.unverified_numbers) > 0
