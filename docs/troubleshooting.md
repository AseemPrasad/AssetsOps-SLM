# Troubleshooting & Diagnostic Guide

## 1. Diagnostics & Log Verification

```bash
# Check container logs
docker compose -f docker/docker-compose.yml logs -f backend

# Verify database connection status
python -m apps.backend.healthcheck
```

---

## 2. Common Issues & Solutions

### Issue 1: Telemetry Stream Stopped
- **Symptom**: Telemetry metrics freeze on frontend workspace.
- **Cause**: Mosquitto MQTT Broker disconnected or container crashed.
- **Remediation**:
  ```bash
  docker compose -f docker/docker-compose.yml restart mqtt
  ```

### Issue 2: SLM Tool Call Loop / Timeout
- **Symptom**: Investigation query spins endlessly and hits 2.5s fallback limit.
- **Cause**: SLM model failed to format valid JSON tool call.
- **Remediation**: Frontend automatically renders Structured Evidence view. Force restart SLM runtime:
  ```bash
  docker compose -f docker/docker-compose.yml restart slm-runtime
  ```

### Issue 3: Audit Chain Verification Mismatch
- **Symptom**: `verify_audit_chain()` returns `TAMPER_DETECTED`.
- **Cause**: Direct database record modification detected.
- **Remediation**: Inspect database access logs and isolate compromised gateway instance.
