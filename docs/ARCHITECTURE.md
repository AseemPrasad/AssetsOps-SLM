# System Architecture Specification

## 1. System Overview

AssetOps-SLM is an offline-first, edge-native Small Language Model (SLM) platform designed for industrial plant telemetry monitoring, automated anomaly detection, Structured Evidence Object (SEO) synthesis, and deterministic investigation.

```mermaid
graph TD
    subgraph Edge Plant Boundary [Industrial Edge Gateway]
        Telemetry[PLC / Industrial Telemetry] -->|MQTT / Modbus| Broker[Mosquitto MQTT Broker]
        Broker -->|Ingest Stream| Engine[Anomaly Engine & Baseline Calculator]
        Engine -->|Store Metrics| DB[(TimescaleDB / SQLite)]
        Engine -->|Trigger SEO| SEO[SEO Assembler]
        SEO -->|Construct SEO| Store[SEO Store]
        
        UI[React / Vite Operational UI] -->|Query / Chat| API[FastAPI Backend Gateway]
        API -->|Invoke Tools| Tools[Deterministic Tool Executor]
        Tools -->|Query Context| DB
        Tools -->|Fetch SEO| Store
        API -->|Formulate Prompt| SLM[Local SLM Runtime / Ollama / llama.cpp]
        SLM -->|Structured Response| API
        API -->|Record Audit| Audit[(Tamper-Evident Audit Ledger)]
    end
```

---

## 2. Layer Separation & Trust Boundaries

The system strictly decouples ML signal extraction from deterministic reasoning and natural language synthesis.

```mermaid
flowchart LR
    DomainML["Domain ML\n(Statistical & Anomaly Detection)"] -->|Produces| Evidence["Evidence\n(SEO, Baselines, Spikes)"]
    Evidence -->|Consumed By| Tools["Tools\n(Deterministic Query Engine)"]
    Tools -->|Context Provision| SLM["SLM\n(NL Synthesis & Reasoning)"]
    SLM -->|Renders Output| UI["UI\n(Operational Dashboard)"]

    style DomainML fill:#e1f5fe,stroke:#0288d1
    style Evidence fill:#e8f5e9,stroke:#388e3c
    style Tools fill:#fff3e0,stroke:#f57c00
    style SLM fill:#f3e5f5,stroke:#7b1fa2
    style UI fill:#eceff1,stroke:#455a64
```

### Layer Definitions

1. **Domain ML**: Pure deterministic statistical algorithms (Z-score, IQR, EWMA, CUSUM) calculating baselines and flags.
2. **Evidence**: Immutable Structured Evidence Objects (SEOs) containing verifiable metric bounds and maintenance context.
3. **Tools**: RBAC-governed, read-only Python functions executing SQL queries against TimescaleDB/SQLite.
4. **SLM**: Local quantized LLM operating as a natural language synthesizer. **Untrusted Component**.
5. **UI**: Operational workspace displaying evidence, tool traces, SLM responses, and audit records.

---

## 3. Allowed vs Forbidden SLM Actions Matrix

| Category | Allowed Actions | Forbidden Actions |
| :--- | :--- | :--- |
| **Data Access** | Read telemetry via tools | Direct SQL queries, raw filesystem access |
| **Control** | Suggest operator inspection tasks | Issue PLC/SCADA commands, write to DB |
| **Reasoning** | Synthesize provided tool outputs | Speculate without tool evidence, hallucinate bounds |
| **Execution** | Invoke predefined tool schema | Execute shell scripts, invoke unlisted APIs |

---

## 4. Component Diagram

```mermaid
componentDiagram
    component [MQTT Broker] as MQTT
    component [Ingestion Engine] as Ingest
    component [TimescaleDB / SQLite] as DB
    component [Anomaly Engine] as Anomaly
    component [SEO Assembler] as SEO
    component [FastAPI Backend] as API
    component [Tool Executor] as Tools
    component [Local SLM Runtime] as SLM
    component [Audit Ledger] as Audit
    component [React Frontend] as UI

    MQTT --> Ingest
    Ingest --> DB
    Anomaly --> DB
    Anomaly --> SEO
    UI --> API
    API --> Tools
    Tools --> DB
    API --> SLM
    API --> Audit
```

---

## 5. Investigation Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Engineer as Plant Engineer
    participant UI as React Workspace
    participant API as FastAPI Backend
    participant Tools as Tool Executor
    participant DB as Database
    participant SLM as SLM Runtime
    participant Audit as Audit Ledger

    Engineer->>UI: Input: "What's changed on compressor 4?"
    UI->>API: POST /api/investigate (query, asset_id)
    API->>Tools: execute_tool("get_asset_baseline_deviation", asset_id="compressor-04")
    Tools->>DB: SELECT baseline, current telemetry
    DB-->>Tools: Metrics (Vibration +31%, Current +18%)
    Tools-->>API: Evidence payload
    API->>SLM: Prompt + Evidence payload
    SLM-->>API: JSON Response (Summary, Cause, Recommended Actions)
    API->>Audit: Append record (query, tool_calls, slm_output, hash)
    API-->>UI: Response + Tool Trace + Evidence References
    UI-->>Engineer: Render Operational Dashboard View
```

---

## 6. Deployment Topology & Offline Resilience

```mermaid
graph TB
    subgraph Edge Gateway Node
        direction TB
        DockerCompose[Docker Compose / Container Runtime]
        
        subgraph Isolated Network
            DB_Container[Database Service]
            MQTT_Container[Mosquitto Broker]
        end
        
        subgraph App Network
            API_Container[Backend API]
            SLM_Container[Ollama / llama.cpp]
            Ingest_Container[Telemetry Ingestion]
        end
        
        subgraph Outbound Sync Network
            Outbox[Outbox Synchronization Daemon]
        end
    end

    Outbox -.->|Async Sync when Online| Cloud[Central Fleet Control Plane]
```

---

## 7. Operational Runbooks Summary

Refer to sub-documents for detailed specifications:
- **Inspect Anomaly**: See [docs/anomaly-detection.md](file:///c:/Users/aseem/OneDrive/Dokumen/AssetOps-SLM/docs/anomaly-detection.md)
- **Investigate Asset**: See [docs/seo-spec.md](file:///c:/Users/aseem/OneDrive/Dokumen/AssetOps-SLM/docs/seo-spec.md)
- **Model Recovery & Rollback**: See [docs/ota-rollouts.md](file:///c:/Users/aseem/OneDrive/Dokumen/AssetOps-SLM/docs/ota-rollouts.md)
- **Disaster Recovery**: See [docs/disaster-recovery.md](file:///c:/Users/aseem/OneDrive/Dokumen/AssetOps-SLM/docs/disaster-recovery.md)
