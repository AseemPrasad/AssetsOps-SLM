# Threat Model & Residual Risk Specification

## 1. Threat Matrix & Mitigations

| Threat Vector | Description | Attack Vector | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Prompt Injection** | Sensor metadata or CMMS text contains hidden instructions | Direct input payload | Sanitize all metadata strings; tools execute read-only SQL |
| **SQL Injection** | Malicious `asset_id` parameter | API Query | Parameterized SQL prepared statements |
| **Model Corruption** | Tampered GGUF binary deployed via OTA | OTA update pipeline | SHA-256 checksum verification before extraction |
| **Audit Tampering** | Attendant modifies past audit record | DB Access | Tamper-evident SHA-256 hash chaining |
| **Tool Exploitation** | SLM attempts to invoke unauthorized system call | SLM function call | Hardcoded Pydantic tool whitelist & execution sandbox |

---

## 2. Trust Boundaries

```mermaid
graph TB
    subgraph Untrusted Zone
        MQTTInput[External Telemetry Payload]
        UserChat[User Free-Text Input]
        CMMSInput[CMMS Work Order Strings]
        SLMRuntime[SLM Inference Engine]
    end
    
    subgraph Trusted Gateway Boundary
        InputSanitizer[Input Sanitizer & Pydantic Validator]
        ToolExecutor[Deterministic Tool Executor]
        Database[(TimescaleDB / SQLite Database)]
        AuditStore[(Cryptographic Audit Log)]
    end
    
    MQTTInput --> InputSanitizer
    UserChat --> InputSanitizer
    CMMSInput --> InputSanitizer
    SLMRuntime --> ToolExecutor
    InputSanitizer --> ToolExecutor
    ToolExecutor --> Database
    ToolExecutor --> AuditStore
```

---

## 3. Security Assumptions & Residual Risk

- **Physical Security**: Edge gateway hardware is assumed to be enclosed in a physically secure industrial cabinet.
- **Residual Risk**: Physical tampering with storage drives before audit log sync could cause localized data loss.
