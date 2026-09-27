# Anomaly Detection Specification

## 1. Detection Architecture

Statistical anomaly detection runs strictly in the edge backend using deterministic algorithms. No LLM or deep learning models are used for primary anomaly detection.

```mermaid
flowchart LR
    Stream[Telemetry Stream] --> Window[Rolling Window Buffer: 6 Hours]
    Window --> Baseline[Baseline Engine: Mean / StdDev / Median / IQR]
    Baseline --> StatTest[Z-Score & Multi-Metric Correlation Test]
    StatTest --> Alert{Anomaly Threshold Exceeded?}
    Alert -->|Yes| Trigger[Emit Anomaly Event & Generate SEO]
    Alert -->|No| Store[Persist Telemetry]
```

---

## 2. Statistical Formulas & Thresholds

### Z-Score Detection
For metric value $x$, baseline mean $\mu$, and standard deviation $\sigma$:
$$ Z = \frac{x - \mu}{\sigma} $$

**Threshold**: $Z > 3.0$ maintained over 3 continuous sampling steps.

### Interquartile Range (IQR) Non-Parametric Bounds
For non-gaussian distributions:
$$ \text{Lower} = Q_1 - 1.5 \times \text{IQR}, \quad \text{Upper} = Q_3 + 1.5 \times \text{IQR} $$

---

## 3. Multi-Metric Correlation Rules

An anomaly on Compressor 04 requires:
1. **Primary Metric**: Vibration Z-score $> 3.0$
2. **Secondary Corroboration**: Current draw increase $> 15\%$ OR Temperature increase $> 10\%$
3. **Spatial Check**: Neighboring equipment (e.g., Compressor 05) within normal baseline ($\pm 1.0 \sigma$).

---

## 4. Runbook: Inspecting Anomaly

1. Open Operational Workspace on `Asset: compressor-04`.
2. Review baseline deviation badges (e.g., `Vibration: +31%`, `Current: +18%`).
3. Verify neighbor spatial status (`compressor-05: NORMAL`).
4. Trigger deterministic query to review raw telemetry stream.
