# Tamper-Evident Audit Specification

## 1. Audit Chain Architecture

Every investigation interaction writes an immutable, cryptographic record into an append-only audit log.

```mermaid
graph LR
    R1["Record N-1\nHash: 0x8A3F..."] -->|Included in Hash| R2["Record N\nHash: SHA256(Hash_N-1 + Payload_N)"]
    R2 -->|Included in Hash| R3["Record N+1\nHash: SHA256(Hash_N + Payload_N+1)"]
```

---

## 2. Hash Calculation Formula

For record $i$:
$$ H_i = \text{SHA-256}\left( H_{i-1} \parallel \text{CanonicalJSON}(P_i) \right) $$

Where:
- $H_0 = \text{SHA-256}("GENESIS\_ASSET_OPS\_SLM")$
- $P_i$ includes `audit_id`, `timestamp`, `operator_id`, `asset_id`, `query`, `tool_calls`, `slm_output`, `latency_ms`.

---

## 3. Audit Verification Algorithm

`verify_audit_chain(start_id, end_id)`
1. Retrieve ordered records from database.
2. Re-compute $H_i$ iteratively using saved previous hash $H_{i-1}$ and canonical payload.
3. If computed $H_i \neq$ stored $H_i$:
   - **Flag**: `TAMPER_DETECTED` at record $i$.
