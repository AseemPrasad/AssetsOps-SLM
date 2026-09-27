# AssetOps-SLM Production Edge Deployment & Disaster Recovery Architecture

## 1. Overview & Single-Command Launch

AssetOps-SLM is packaged for edge deployment on Linux industrial mini-PCs / edge gateways using Docker Compose.

### Single-Command Stack Launch:
```bash
docker compose -f docker/docker-compose.yml up -d --build
```

---

## 2. Containerized Edge Services & Network Topology

| Service Name | Image | Network | Health Check Command | Limits (CPU / RAM) | Exposed Ports |
|---|---|---|---|---|---|
| `timescaledb` | `timescale/timescaledb:2.14.2-pg16` | `data_net` (internal) | `pg_isready` | 2.0 CPUs / 2048M | None (Internal) |
| `mqtt_broker` | `eclipse-mosquitto:2.0.18` | `data_net` (internal) | `mosquitto_sub` | 1.0 CPUs / 512M | 1883 |
| `slm_runtime` | `ollama/ollama:0.1.32` | `internal_backend_net` | `curl /api/tags` | 4.0 CPUs / 4096M | None (Internal) |
| `backend` | `assetops_backend:latest` | `internal_backend_net`, `data_net`, `frontend_net` | `curl /api/v1/health` | 2.0 CPUs / 2048M | None (Internal) |
| `frontend` | `assetops_frontend:latest` | `frontend_net` | `curl /` | 1.0 CPUs / 512M | 3000 |
| `prometheus` | `prom/prometheus:v2.51.0` | `internal_backend_net`, `frontend_net` | Prometheus Scrape | 1.0 CPUs / 512M | 9090 |

---

## 3. Air-Gapped & Offline Security

- **Network Isolation**: Backend and database services reside on isolated internal networks (`data_net`, `internal_backend_net`) with no outbound Internet routing required.
- **Local Model Ingestion**: SLM runtime executes models stored locally in persistent Docker volume `model_state_data`.
- **Database Credentials**: Managed via external environment variables (`.env`). Database ports are **NOT exposed publicly**.

---

## 4. Model State & 12-Step Promotion / Automatic Rollback Sequence

Model lifecycle directories:
- `/models/active/`: Promoted known-good model.
- `/models/fallback/`: Preserved known-good fallback model.
- `/models/incoming/`: Candidate model during verification.

### 12-Step Update Sequence:
1. Copy new artifact to `/models/incoming/`.
2. Verify SHA-256 checksum.
3. Validate manifest (`model_id`, `version`, `architecture`, `quantization`).
4. Load candidate model into runtime.
5. Execute health test.
6. Execute synthetic tool-calling tests (**NO interaction with physical equipment**).
7. Run latency smoke test.
8. Mark candidate healthy.
9. Preserve current active model in `/models/fallback/`.
10. Atomically promote candidate to `/models/active/`.
11. Monitor runtime metrics.
12. **Automatic Rollback**: Automatically restores `/models/fallback/` if health checks fail.

---

## 5. Disaster Recovery: Backup & Restore Scripts

### Backup DB, Config, Audit Data & Model Manifests:
```bash
python scripts/dr_backup_restore.py backup --out ./backups/2026-09-28
```

### Restore System State:
```bash
python scripts/dr_backup_restore.py restore --src ./backups/2026-09-28
```
