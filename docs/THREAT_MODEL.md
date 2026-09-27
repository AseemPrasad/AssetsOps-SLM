# AssetOps-SLM Comprehensive Threat Model & Security Hardening Architecture

## 1. Executive Summary
AssetOps-SLM is an industrial anomaly investigation engine combining Small Language Models (SLMs), TimescaleDB telemetry, and deterministic tool execution on edge gateways. Because this system operates adjacent to Operational Technology (OT) networks (PLCs, SCADA, DCS), security-in-depth is paramount.

---

## 2. Trust Boundaries

```
[ UNTRUSTED ZONE ]                 [ TRUSTED BOUNDARY ]             [ READ-ONLY INDUSTRIAL ZONE ]
------------------                 --------------------             -----------------------------
- Operators / Web UI   ----JWT--->  API Security Middleware
- Telemetry Ingestion  --MQTT--->  Field Sanitizer Engine
- SLM Outputs         --JSON--->  Constrained Tool Executor  --->  PLC / SCADA Read-Only Adapters
- OTA Downloads       --HTTPS-->  State Manager (Checksum)
```

| Boundary Component | Trust Classification | Rationale & Security Controls |
| :--- | :--- | :--- |
| **SLM Model Runtime** | **UNTRUSTED** | Generative models can hallucinate, attempt tool manipulation, or output unsafe text. Constrained execution schema validation and deterministic fallback enforce strict boundaries. |
| **User Inputs / Queries** | **UNTRUSTED** | May contain prompt injection attempts or hostile XSS strings. Sanitized prior to system prompt insertion. |
| **Telemetry & Metadata** | **UNTRUSTED** | Sensor names, asset tags, and units ingested over MQTT can be spoofed or carry embedded prompt injection payloads. Sanitized on ingestion & evidence assembly. |
| **CMMS Free Text / Notes** | **UNTRUSTED** | Maintenance notes written by personnel are untrusted strings. Sanitized via HTML escaping and directive removal. |
| **Tool Execution Engine** | **TRUSTED** | Enforces RBAC permissions, Pydantic argument constraints, parameter pattern validation, and audit logging before calling database routines. |
| **PLC / SCADA Systems** | **EXTERNAL READ-ONLY** | Zero write, modify, start, or stop functions exist. Modbus and OPC-UA adapters strictly reject mutation commands with `ProtocolAccessDeniedError`. |

---

## 3. Threat Matrix & Implemented Mitigations

| Threat ID | Threat Description | Attack Vector | Security Mitigation Implemented | Residual Risk |
| :--- | :--- | :--- | :--- | :--- |
| **TM-01** | **Malicious SLM Output** | SLM generates hostile text or attempts arbitrary code execution. | Constrained JSON grammar validation (`{action, tool_name, tool_args}`), prompt injection sanitization, fail-closed fallback. | Low (SLM output is non-executable text). |
| **TM-02** | **Prompt Injection via Telemetry** | Hostile strings embedded in sensor names or asset tags. | `sanitize_untrusted_text()` escapes HTML and strips prompt injection keywords (`SYSTEM PROMPT:`, `EXECUTE TOOL:`) across all evidence fields. | Low. |
| **TM-03** | **Malicious CMMS Text** | Injection vectors inside maintenance log commentary. | Recursive evidence structure sanitization before prompt assembly. | Low. |
| **TM-04** | **SQL Injection** | Hostile SQL string in `asset_id` or tool arguments. | Strict Pydantic regex pattern validation (`^[a-zA-Z0-9_-]+$`) and SQLAlchemy parameterized queries. | Minimal. |
| **TM-05** | **Tool Argument Manipulation** | Extra or out-of-bounds fields passed to tools. | Pydantic `extra='forbid'` constraints and range validators (e.g. `hours: 1..168`). | Minimal. |
| **TM-06** | **Unauthorized Asset Access** | User requests asset outside allowed plant/zone. | JWT claim verification enforcing `allowed_zones` matching asset `zone_id`. | Low. |
| **TM-07** | **Stolen JWT** | Attacker uses intercepted token. | Short token TTL (60 mins), PBKDF2-HMAC-SHA256 password hashing, TLS transport. | Low. |
| **TM-08** | **Compromised Edge Gateway** | Attacker gains local shell access on gateway. | Unexposed DB ports by default, isolated docker networks, role-separated DB users, immutable audit chain. | Low. |
| **TM-09** | **Malicious Model Artifact** | Tampered model weights deployed to gateway. | SHA-256 checksum verification, model manifest signature validation, 12-step atomic update sequence. | Low. |
| **TM-10** | **Corrupted Model Artifact** | Partial artifact download over spotty edge connection. | Atomic update sequence verifies SHA-256 checksum in `/incoming/` before promotion. | Minimal. |
| **TM-11** | **Malicious OTA Update** | Rogue update pushed via fleet control-plane. | Gateway identity verification (mTLS / certificate fingerprinting), staged canary rollouts, automatic safety gates. | Low. |
| **TM-12** | **Audit Tampering** | Attacker attempts to modify historical investigation logs. | Append-only DB rules, SHA-256 tamper-evident hash chaining (`prev_hash + payload`), verification CLI. | Low. |
| **TM-13** | **Network Interception** | Eavesdropping on internal edge API calls. | Isolated internal Docker networks (`internal_backend_net`, `data_net`), mTLS identity provider. | Low. |
| **TM-14** | **Replay Attack** | Attacker replays OTA deployment or register request. | Timestamped heartbeats and deployment status tracking with nonces/request IDs. | Low. |
| **TM-15** | **Gateway Impersonation** | Rogue PC impersonates valid plant gateway. | `IdentityVerificationProvider` validates client certificates against enterprise CA or dev fingerprint. | Low. |
| **TM-16** | **Excessive Tool Usage** | SLM loops repeatedly invoking tools. | Tool call depth limit (`MAX_RECURSION_DEPTH = 3`), rate limiting (`RateLimitMiddleware`). | Minimal. |
| **TM-17** | **Denial of Service (DoS)** | Attacker sends massive payload bodies. | `RequestSizeLimitMiddleware` enforcing 100 KB payload ceiling (HTTP 413). | Low. |
| **TM-18** | **Malformed Telemetry** | Corrupted MQTT telemetry packets flood ingestion. | Ingestion validation router sending malformed packets to Dead Letter Queue (DLQ). | Minimal. |
| **TM-19** | **Sensor Spoofing** | Fake sensor values posted to trigger false anomalies. | Z-Score anomaly calibration, statistical baseline comparison, data quality flags. | Low. |

---

## 4. Verification & Static Security Checks

Security controls are automatically validated via the automated pytest suite (`tests/security/test_security.py`):
- `test_rbac_roles_and_permissions`: Verifies strict role-based tool execution boundaries.
- `test_cross_zone_access_restriction`: Validates multi-zone JWT authorization.
- `test_prompt_injection_sanitization_in_fields`: Tests neutralization of hostile prompt directives.
- `test_architectural_no_write_control_interfaces`: Confirms zero write capabilities exist for OT protocols.
- `test_sql_injection_rejection_in_asset_id`: Verifies input validation on database parameters.
- `test_oversized_request_payload_rejection`: Validates HTTP 413 DoS middleware protection.
- `test_invalid_model_manifest_and_corrupt_checksum_rejection`: Verifies state manager SHA-256 artifact integrity enforcement.
