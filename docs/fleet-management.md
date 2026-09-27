# Fleet Management Specification

## 1. Architecture & Protocol

The Fleet Management service handles multi-gateway telemetry synchronization, configuration delivery, and heartbeat tracking.

```mermaid
sequenceDiagram
    participant Gateway as Edge Gateway
    participant Control as Fleet Control Plane
    
    Gateway->>Control: POST /control-plane/register (Device Cert, Hardware ID)
    Control-->>Gateway: 201 Created (Gateway Token)
    
    loop Every 60 seconds
        Gateway->>Control: POST /control-plane/heartbeat (Status, Software Version)
        Control-->>Gateway: 200 OK (Pending Manifest updates)
    end
```

---

## 2. Zero-Touch Provisioning (ZTP) Flow

1. Gateway boots up and connects to secure local network.
2. Bootstrap agent reads hardware UUID and authenticates using factory mTLS cert.
3. Gateway downloads assigned site configuration and active model manifest.
4. Services start automatically and begin telemetry ingestion.
