# Training & Fine-Tuning Specification

## 1. Local Learning Pipeline Architecture

The local training pipeline converts operator-verified feedback into fine-tuning datasets (SFT & DPO) without exposing raw plant telemetry.

```mermaid
graph LR
    Feedback[Operator Feedback / Corrections] --> Sanitize[Data Sanitizer & PII Redactor]
    Sanitize --> Dataset[JSONL Dataset Exporter]
    Dataset --> SFT[Supervised Fine-Tuning / LoRA Config]
    Dataset --> DPO[Direct Preference Optimization Config]
```

---

## 2. Privacy & Export Protocols

1. **Redaction**: Operator identifiers replaced with pseudonymous hashes; plant specific string names replaced with generic tokens.
2. **Offline Isolation**: Fine-tuning occurs strictly on isolated staging nodes or secure central training clusters.
