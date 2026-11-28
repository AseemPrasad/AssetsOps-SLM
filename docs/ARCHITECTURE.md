# System Architecture & Technical Specification

## 1. Architectural Philosophy & C4 Model

AssetOps-SLM is engineered for high-availability edge industrial environments under strict IEC 62443 and ISA-95 standards.
The system is partitioned into autonomous tiers to ensure zero plant disruption, fail-closed safety, and offline operability.

### 1.1 Level 1: System Context Diagram

```
+-------------------------------------------------------------------------------+
|                             INDUSTRIAL ASSET ECOSYSTEM                         |
+-------------------------------------------------------------------------------+
|                                                                               |
|   +-------------------+    Telemetry Points     +-------------------------+   |
|   | Machinery Sensors | ----------------------> | AssetOps-SLM Edge Box   |   |
|   | (Vibe, Temp, Pres)|  (Modbus/OPC-UA/MQTT)   | (Purdue Level 3 DMZ)    |   |
|   +-------------------+                         +------------+------------+   |
|                                                              |                |
|                                      Approved Work Orders    |                |
|                                      & Handover Dossiers     | (HTTPS / OSLC) |
|                                                              v                |
|                                                 +-------------------------+   |
|                                                 | Enterprise CMMS / ERP   |   |
|                                                 | (SAP PM / IBM Maximo)   |   |
|                                                 +-------------------------+   |
+-------------------------------------------------------------------------------+
```

### 1.2 Level 2: Container Topology

The edge deployment consists of five isolated containerized microservices:

1. **`mqtt_broker` (`eclipse-mosquitto:2.0.18`)**:
   - Hardened MQTTS broker listening on port 8883.
   - Requires mutual x509 client certificate authentication.
2. **`edge_slm_engine` (`ollama` / `llama.cpp`)**:
   - Internal-only inference service hosting quantized GGUF weights (`Qwen2.5-Coder` / `Phi-3`).
   - Bound strictly to the private OT container bridge (`ot_telemetry_net`), entirely isolated from corporate networks.
3. **`timescaledb` / `sqlite_wal`**:
   - Dual-mode time-series persistence.
   - Uses Write-Ahead Logging (WAL) with strict transactional locking for local durability.
4. **`edge_api` (FastAPI / Python 3.12+)**:
   - The primary industrial backend hosting the ingestion pipeline, dual-tier anomaly engine, deterministic SLM orchestrator, and outbox syncer.
   - Dual-homed network bridge: interfaces with OT telemetry internally while providing authenticated APIs to the operator network.
5. **`web` (React 19 / Vite / TailwindCSS)**:
   - Modern operator dashboard providing real-time telemetry streaming, interactive FFT spectral waterfalls, and one-click diagnostic runbooks.

---

## 2. End-to-End Telemetry Lifecycle

```
[Raw Physical Sensor]
        |
        v
[Ingestion Protocol Adapter: OPC-UA / Modbus / MQTT]
        |
        v
[Canonical Envelope Normalization & Unit Standardizer]
        |
        +---> [Duplicate Deduplicator (Ring Buffer)]
        |
        v
[TimescaleDB Hypertable / SQLite WAL Buffer]
        |
        v
[Dual-Tier Anomaly Detection Engine]
  +-- Tier 1: Rolling Robust Z-Score (Median / MAD)
  +-- Tier 2: Unsupervised Multivariant Isolation Forest
  +-- Signal DSP: Daubechies Wavelet Denoising & FFT Feature Extractor
        |
        v (If Anomaly Score > 0.70 & Cooldown Satisfied)
[Structured Evidence Object (SEO) Builder]
        |
        v (SEO Stamped with Cryptographic Hash)
[Deterministic SLM Investigation Orchestrator]
  +-- Prompt Injection Sanitizer & Grounding Pre-Flight
  +-- SLM Generation via Enforced GBNF Grammar (Valid JSON Discriminated Schema)
  +-- Bounded Tool Invocation (RBAC Gated, 5.0s Timeout Budget)
  +-- Numerical Grounding Verification Engine (|claimed - true| <= 0.05)
        |
        v
[Tamper-Evident SHA-256 Audit Log Append]
        |
        +---> [Operator UI Diagnostic Card (React / WebSocket)]
        |
        v
[Reliable Outbox Sync Flusher]
        | (Exponential Backoff with Jitter)
        v
[Enterprise CMMS: SAP PM / IBM Maximo / Local Buffer]
```

---

## 3. Database Concurrency & Offline Durability

In remote edge environments, intermittent network partitions and power loss are common. AssetOps-SLM enforces:
* **SQLite WAL Mode (`PRAGMA journal_mode=WAL`)**:
  - Allows concurrent read queries from the web dashboard while the ingestion service writes batch telemetry at 100 Hz.
  - Synchronous disk commits (`PRAGMA synchronous=NORMAL`) maintain zero corrupted pages across abrupt power drops.
* **Bounded Outbox Buffer**:
  - If SAP PM or IBM Maximo are unreachable due to WAN link failure, work orders are stored in an append-only outbox table with status `QUEUED_FOR_OUTBOX_SYNC`.
  - The background outbox worker drains pending orders as soon as network reachability is restored.
* **Audit Logger Concurrency**:
  - Audit records utilize an in-process thread-safe lock (`_AUDIT_WRITE_LOCK`) ensuring that parallel tool calls never produce branching or split-brain SHA-256 hash chains.
