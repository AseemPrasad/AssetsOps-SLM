import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from pydantic import BaseModel, Field


class SpectralFeatures(BaseModel):
    rms_velocity: float
    peak_amplitude: float
    crest_factor: float
    kurtosis: float
    dominant_frequency_hz: float
    spectral_energy: float
    iso_severity_zone: str  # ZONE_A, ZONE_B, ZONE_C, ZONE_D


class VibrationSignalProcessor:
    """
    Digital Signal Processing (DSP) Engine for Industrial Vibration Monitoring.
    Computes Fast Fourier Transforms (FFT), Spectral Kurtosis, Crest Factor,
    and ISO 10816-3 RMS velocity severity zones.
    """

    @staticmethod
    def compute_spectral_features(
        raw_wave: List[float], sampling_rate_hz: float = 1000.0
    ) -> SpectralFeatures:
        """
        Processes a block of vibration acceleration/velocity waveforms.
        """
        if not raw_wave or len(raw_wave) < 8:
            return SpectralFeatures(
                rms_velocity=0.0,
                peak_amplitude=0.0,
                crest_factor=1.0,
                kurtosis=3.0,
                dominant_frequency_hz=0.0,
                spectral_energy=0.0,
                iso_severity_zone="ZONE_A",
            )

        data = np.array(raw_wave, dtype=np.float64)
        mean_val = np.mean(data)
        zero_centered = data - mean_val

        # 1. RMS Velocity (Root Mean Square)
        rms = float(np.sqrt(np.mean(zero_centered**2)))

        # 2. Peak amplitude & Crest Factor (peak / RMS) - early bearing impact detector
        peak = float(np.max(np.abs(zero_centered)))
        crest_factor = float(peak / (rms + 1e-9))

        # 3. Kurtosis (4th moment / variance^2) - impulsive shock indicator
        std_dev = np.std(zero_centered)
        if std_dev > 1e-9:
            kurtosis = float(np.mean(zero_centered**4) / (std_dev**4))
        else:
            kurtosis = 3.0

        # 4. FFT Spectral Analysis
        fft_magnitudes = np.abs(np.fft.rfft(zero_centered))
        frequencies = np.fft.rfftfreq(len(zero_centered), d=1.0 / sampling_rate_hz)

        # Ignore DC component
        if len(fft_magnitudes) > 1:
            dominant_idx = np.argmax(fft_magnitudes[1:]) + 1
            dominant_freq = float(frequencies[dominant_idx])
            spectral_energy = float(np.sum(fft_magnitudes[1:] ** 2) / len(fft_magnitudes))
        else:
            dominant_freq = 0.0
            spectral_energy = 0.0

        # 5. ISO 10816-3 Severity Zones (Rigid medium industrial machines Class II/III)
        # Zone A: <= 1.8 mm/s (Good)
        # Zone B: 1.8 - 4.5 mm/s (Acceptable / Unrestricted long-term)
        # Zone C: 4.5 - 7.1 mm/s (Alert / Restricted operation)
        # Zone D: > 7.1 mm/s (Critical / Immediate trip recommendation)
        if rms <= 1.8:
            zone = "ZONE_A"
        elif rms <= 4.5:
            zone = "ZONE_B"
        elif rms <= 7.1:
            zone = "ZONE_C"
        else:
            zone = "ZONE_D"

        return SpectralFeatures(
            rms_velocity=round(rms, 3),
            peak_amplitude=round(peak, 3),
            crest_factor=round(crest_factor, 2),
            kurtosis=round(kurtosis, 2),
            dominant_frequency_hz=round(dominant_freq, 1),
            spectral_energy=round(spectral_energy, 3),
            iso_severity_zone=zone,
        )
