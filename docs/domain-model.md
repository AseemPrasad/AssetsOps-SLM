# Domain Model Specification

## 1. Core Domain Entities

```mermaid
erDiagram
    ASSET ||--o{ TELEMETRY_METRIC : generates
    ASSET ||--o{ ANOMALY_EVENT : experiences
    ASSET ||--o{ CMMS_RECORD : maintains
    ANOMALY_EVENT ||--|| SEO : packages
    SEO ||--o{ INVESTIGATION : references
    INVESTIGATION ||--|| AUDIT_RECORD : records
```

---

## 2. Entity Definitions

### Asset Entity
Represents physical industrial equipment managed by the edge gateway.
- `asset_id` (string, PK): Unique identifier (e.g., `compressor-04`).
- `name` (string): Human-readable label.
- `zone` (string): Physical plant area (e.g., `Zone-2`).
- `asset_type` (string): Category (e.g., `Centrifugal Compressor`).
- `criticality` (string): `HIGH`, `MEDIUM`, `LOW`.

### Telemetry Metric Entity
High-frequency time-series measurement.
- `timestamp` (datetime): UTC timestamp.
- `asset_id` (string, FK): Reference to Asset.
- `vibration` (float): Vibration measurement in mm/s.
- `current` (float): Amperage draw in Amps.
- `temperature` (float): Operating temperature in Celsius.

### Anomaly Event Entity
Statistical anomaly detected by the statistical engine.
- `event_id` (string, PK): UUID.
- `asset_id` (string, FK): Affected asset.
- `start_time` (datetime): Onset timestamp.
- `severity` (string): `INFO`, `WARNING`, `CRITICAL`.
- `status` (string): `ACTIVE`, `ACKNOWLEDGED`, `RESOLVED`.

### Structured Evidence Object (SEO) Entity
Self-contained evidence bundle created for SLM context.
- `seo_id` (string, PK): UUID.
- `event_id` (string, FK): Triggering anomaly event.
- `metrics_summary` (JSON): Baseline vs peak values.
- `cmms_history` (JSON): Recent maintenance records.
- `neighbor_status` (JSON): Spatial correlation data.

### Audit Record Entity
Tamper-evident record of operational investigation.
- `audit_id` (string, PK): Monotonic UUID.
- `previous_record_hash` (string): SHA-256 hash of previous record.
- `canonical_payload` (string): JSON payload string.
- `current_record_hash` (string): SHA-256 hash of current entry.
