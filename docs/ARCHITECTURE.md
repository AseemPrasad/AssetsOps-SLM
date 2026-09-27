# AssetOps-SLM Architecture & Safety Specification

## Core Architectural Principle
`Industrial Telemetry → Deterministic Anomaly Detection → Structured Evidence Object (SEO) → Deterministic Tool Layer → Constrained Local SLM → Professional Investigation Interface`

The Small Language Model (SLM) is **NOT** the source of truth. The SLM is treated as an **untrusted intent/interpretation component**. Domain ML models, TimescaleDB/PostgreSQL databases, deterministic tools, and explicit evidence are the authoritative source of truth.

---

## Technical Goals Implemented

1. **Complete Local Development System**: Fully runnable without external cloud services or live industrial hardware.
2. **Deterministic Telemetry Simulator**: Simulates multi-sensor time series for industrial assets (`PUMP-101`, `TURBINE-202`, `COMPRESSOR-303`) with inject-able anomaly regimes (`BEARING_DEGRADATION`, `CAVITATION`, `THERMAL_RUNAWAY`).
3. **MQTT Ingestion & Read-Only Protocol Boundary**: Async MQTT ingestion; OPC-UA and Modbus boundaries explicitly raise `ProtocolAccessDeniedError` on any write attempt.
4. **TimescaleDB / PostgreSQL Storage**: Scalable telemetry & anomaly storage with async SQLAlchemy ORM.
5. **Deterministic Anomaly Detection**: Combines Rolling Z-Score, Isolation Forest, and ISO 10816 domain rules. Raw z-scores are explicitly labeled `is_calibrated=False`.
6. **Versioned Structured Evidence Objects (SEO v1.0.0)**: Standardized, immutable evidence objects containing snapshot telemetry, z-scores, candidate rules, and system state.
7. **Deterministic Investigation Tools**: Pydantic-validated tools (`get_equipment_telemetry`, `get_anomaly_details`, `get_sensor_specs`, `get_maintenance_history`, `get_similar_past_incidents`) with hard row limits and RBAC permissions.
8. **Constrained SLM Tool Calling Loop**: Maximum 3 tool calls per request. Enforces strict schema validation, authorization check, tool execution, and bounded response synthesis.
9. **Fail-Closed Fallback Engine**: If SLM proposal parsing fails, tool argument validation fails, tool execution times out, or model health check fails, the system safely bypasses SLM and exposes direct deterministic SEO evidence.
10. **Tamper-Evident SHA-256 Audit Logging**: Append-only audit trail with SHA-256 block chaining (`current_hash = SHA256(prev_hash + log_data)`) and chain verification.
11. **Edge Deployment & Fleet Management**: Edge Docker Compose manifests with pinned container tags and OTA canary deployment foundations.

---

## Response Structure Standard

All SLM investigation responses strictly distinguish three categories of information:
1. `### OBSERVED TELEMETRY & EVIDENCE`: Directly measured values present in telemetry or retrieved from database tools.
2. `### DERIVED MATHEMATICAL METRICS`: Computed deltas, rates of change, z-scores, and statistical indicators.
3. `### HYPOTHESIZED INTERPRETATIONS (REQUIRES HUMAN VERIFICATION)`: Non-verifiable interpretative hypotheses clearly labeled as requiring physical technician verification.
