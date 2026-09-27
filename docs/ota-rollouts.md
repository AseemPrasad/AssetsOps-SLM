# Over-The-Air (OTA) Rollouts & Model Updates

## 1. Atomic Model Update Sequence

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Downloading: Receive New Manifest
    Downloading --> VerifyChecksum: Download Complete
    VerifyChecksum --> Staging: SHA-256 Match
    VerifyChecksum --> Failed: SHA-256 Mismatch
    Staging --> HotSwap: Execute Health Check
    HotSwap --> Active: Symlink Updated
    HotSwap --> Rollback: Health Check Failed
    Rollback --> Active: Symlink Restored to Fallback
```

---

## 2. Model Manifest Schema
```json
{
  "model_id": "assetops-slm-q4",
  "version": "v1.2.0",
  "checksum_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "runtime": "ollama",
  "compatibility_min_api": "1.0.0"
}
```

---

## 3. Rollback Runbook

If a newly deployed model exhibits high error rates or invalid schemas:
```bash
# Execute model rollback script
python -m apps.edge_management.rollback --force

# Verify active symlink target
ls -la /var/lib/assetops/models/active
```
