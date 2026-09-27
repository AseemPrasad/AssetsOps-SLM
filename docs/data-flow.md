# Data Flow Specification

## 1. End-to-End Pipeline Overview

This document specifies the data transformation pipeline from industrial sensor telemetry generation down to user workspace visualization and audit logging.

```mermaid
flowchart TD
    A[Industrial Sensors / Simulator] -->|JSON Telemetry Payload| B[Mosquitto MQTT Broker]
    B -->|Topic: telemetry/+/data| C[Ingestion Engine Listener]
    C -->|Batch Insert| D[(TimescaleDB / SQLite Sensor Table)]
    D -->|Rolling Window Evaluation| E[Statistical Anomaly Engine]
    E -->|Baseline Calculation & Threshold Violation| F[SEO Assembler]
    F -->|JSON Schema Artifact| G[(SEO Store / Anomaly Events)]
    G -->|Event Trigger| H[FastAPI Gateway]
    H -->|Query Tool Requests| I[Deterministic Tool Executor]
    I -->|Verifiable Context| J[Local SLM Runtime]
    J -->|Structured Response Payload| K[React Operational Workspace]
    H -->|Canonical Log Record| L[(Tamper-Evident Audit Storage)]
```

---

## 2. Ingestion & Pre-processing Phase

### Telemetry Packet Schema
```json
{
  "timestamp": "2026-09-28T01:00:00Z",
  "asset_id": "compressor-04",
  "metrics": {
    "vibration_mm_s": 4.2,
    "current_amps": 142.5,
    "temperature_c": 78.3
  },
  "metadata": {
    "location": "Zone 2",
    "firmware_version": "v2.1.4"
  }
}
```

### Ingestion Requirements
- **Frequency**: 1 Hz nominal per asset.
- **Validation**: Schema verification on arrival; invalid packets drop to dead-letter queue.
- **Persistence**: Written synchronously to metric database with hypertable partitioning.

---

## 3. SEO Synthesis Phase

When anomaly conditions persist beyond rolling window limits (e.g., Z-score > 2.5 over 15 minutes):
1. **Window Query**: Extract 6-hour metric history.
2. **Context Enrichment**: Fetch CMMS maintenance records and neighbor asset state.
3. **Canonical SEO Output**: Produce immutable JSON artifact.

---

## 4. Investigation & Query Flow

1. User sends prompt via workspace UI (`POST /api/investigate`).
2. Backend queries current active SEO for target asset.
3. Tool engine retrieves exact baseline values and deviation statistics.
4. SLM formats narrative synthesis based strictly on tool outputs.
5. Audit log appends cryptographic hash of request, context, tools, and response.
