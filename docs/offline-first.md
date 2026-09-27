# Offline-First Architecture Specification

## 1. Local Edge Autonomy

The edge gateway operates completely autonomously without needing active WAN, Internet, or central cloud connectivity.

```mermaid
graph TD
    Ingest[Local Telemetry Ingestion] --> LocalDB[(Edge TimescaleDB / SQLite)]
    LocalDB --> Anomaly[Local Anomaly Engine]
    Anomaly --> SEO[Local SEO Assembler]
    SEO --> SLM[Local SLM Runtime]
    
    SLM --> Outbox[Local Outbox Queue]
    Outbox --> NetCheck{WAN Available?}
    NetCheck -->|Yes| ControlPlane[Central Cloud Sync]
    NetCheck -->|No| LocalStore[Retain in SQLite Outbox Table]
```

---

## 2. Outbox Synchronization Mechanism

1. **Transactional Enqueue**: Every investigation and audit log record is written to `outbox_events` table locally in the same transaction.
2. **Backoff Daemon**: Retries sync with exponential backoff (`initial=2s`, `max=300s`, `factor=2.0`).
3. **Queue Boundaries**: Maximum outbox size set to 100,000 events; older non-critical events pruned if capacity exceeded during prolonged outages.
