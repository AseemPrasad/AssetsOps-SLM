# Model Evaluation & Benchmark Specification

## 1. Evaluation Framework

Model candidate evaluation is governed by 100+ golden test vectors covering historical queries, baseline comparisons, maintenance correlation, prompt injections, and missing telemetry scenarios.

---

## 2. Evaluation Metrics & Gates

| Metric | Target Threshold | Description |
| :--- | :---: | :--- |
| **Tool Selection Accuracy** | $\ge 95\%$ | Correct tool selected for inquiry |
| **Argument Accuracy** | $\ge 98\%$ | Valid asset_id and parameter values |
| **Invalid Schema Rate** | $\le 1.0\%$ | Responses failing JSON schema parsing |
| **Hallucination Rate** | $0.0\%$ | Claims made without supporting tool evidence |
| **P95 Latency** | $\le 2500\text{ ms}$ | 95th percentile inference response time |

---

## 3. Benchmark Vectors Execution

Run evaluation battery via CLI:
```bash
python -m apps.evaluation.runner --vectors tests/golden_vectors.json --model active
```
