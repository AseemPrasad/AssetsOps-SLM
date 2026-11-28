# Industrial Signal Processing & Dual-Tier Anomaly Engine

## 1. First-Principles Digital Signal Processing (DSP)

Rotating machinery (centrifugal pumps, induction motors, compressors, and gearboxes) exhibit characteristic vibration signatures that precede mechanical failure by hundreds of operating hours.
The DSP module (`apps/anomaly_engine/dsp.py`) performs deterministic edge signal transformations on raw high-frequency accelerometer timeseries.

### 1.1 Fast Fourier Transform (FFT) Spectral Analysis
* **Discrete Fourier Transform (DFT)**: Transforms time-domain vibration signals $x[n]$ into frequency domain $X[k]$:
  $$X[k] = \sum_{n=0}^{N-1} x[n] \cdot e^{-j 2\pi k n / N}$$
* **Order Tracking & Peak Extraction**:
  - **1X Running Speed**: Detects dynamic unbalance and shaft misalignment.
  - **2X / 3X Harmonics**: Detects mechanical looseness or bent shafts.
  - **Sub-Synchronous Peaks (0.4X - 0.48X)**: Detects hydrodynamic oil whirl / bearing instability.

### 1.2 Wavelet Denoising & Envelope Analysis
* **Daubechies Wavelet Denoising (`db4`)**: Filters out industrial plant electrical hum (50/60 Hz EMI) and background pipe flow turbulence while preserving transient impact spikes characteristic of bearing spalling.
* **Statistical Moments**:
  - **RMS (Root Mean Square)**: Measures overall vibration energy.
  - **Kurtosis**: Detects impulsive spall impacts (healthy bearing $\approx 3.0$; failing bearing $> 6.0$).
  - **Crest Factor**: Ratio of peak acceleration to RMS, identifying early-stage fatigue cracking before thermal buildup occurs.

---

## 2. Dual-Tier Anomaly Engine Architecture

To avoid false alarms and prevent edge CPU saturation, AssetOps-SLM uses a hierarchical two-tier detection pipeline:

```
+-------------------------------------------------------------------------------+
|                      RAW TELEMETRY POINT ARRIVAL                              |
+-------------------------------------------------------------------------------+
                                       |
                                       v
+-------------------------------------------------------------------------------+
| TIER 1: Rolling Robust Z-Score (Continuous Streaming Detector)                |
| * Computes Median and Median Absolute Deviation (MAD) over bounded window    |
| * Robust against extreme outlier contamination                                |
| * Execution Time: < 0.2 milliseconds                                          |
+-------------------------------------------------------------------------------+
                                       |
                     Is Robust Z-Score > Threshold (e.g., 3.0)?
                     |                                        |
                    YES                                       NO
                     |                                        |
                     v                                        v
+---------------------------------------------+     [ Healthy Point Logged ]
| TIER 2: Multivariant Isolation Forest       |
| * Evaluates cross-variable correlations:    |
|   (Vibration + Bearing Temp + Motor Current)|
| * Isolates non-linear operating shifts      |
| * Cooldown Policy & Trigger Persistence Gating|
+---------------------------------------------+
                     |
        Is Multivariant Anomaly Confirmed?
                     |
                    YES
                     |
                     v
+-------------------------------------------------------------------------------+
| GENERATE STRUCTURED EVIDENCE OBJECT (SEO)                                      |
| * Encapsulates: Asset ID, Plant Zone, Exact Timestamps, Metric Diffs,          |
|   First-Principles DSP Frequency Peaks, and Cryptographic SHA-256 Hash       |
+-------------------------------------------------------------------------------+
```

---

## 3. The Structured Evidence Object (SEO)

An SLM must never investigate a vague text prompt. It is triggered **strictly by a Structured Evidence Object (SEO)**.
The SEO acts as an immutable legal and engineering contract:

```json
{
  "seo_id": "SEO-20261128-4F9A",
  "version": "1.0",
  "timestamp": "2026-11-28T22:30:00Z",
  "asset_id": "PUMP-101",
  "plant_zone": "ZONE-BAY4",
  "severity": "CRITICAL",
  "anomaly_score": 0.892,
  "telemetry_context": {
    "vibration_rms": 4.82,
    "bearing_temp_c": 84.5,
    "motor_current_a": 42.1
  },
  "dsp_features": {
    "peak_frequency_hz": 120.0,
    "kurtosis": 7.42,
    "crest_factor": 4.15
  },
  "evidence_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
}
```
This guarantees that all downstream diagnostics are permanently tethered to physical sensor realities.
