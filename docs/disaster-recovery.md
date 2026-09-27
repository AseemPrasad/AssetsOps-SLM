# Disaster Recovery Specification

## 1. Failure Scenarios & Recovery Strategies

| Failure Mode | Automated Action | Manual Recovery Procedure |
| :--- | :--- | :--- |
| **Database Corruption** | System enters Read-Only SEO mode | Restore from latest nightly SQLite/Timescale dump |
| **SLM Container Crash** | Auto-fallback to Structured Evidence UI | Restart SLM container: `docker restart slm-runtime` |
| **Ingestion Engine Crash** | Telemetry buffered in MQTT Broker | Restart Ingestion: `docker restart ingestion-engine` |
| **Edge Gateway Hardware Failure** | Hot-standby node activated via ZTP | Provision new gateway using ZTP recovery image |

---

## 2. Backup & Restore Runbook

### Backup Database & Audit Ledger
```bash
# Export SQLite database dump
sqlite3 /var/lib/assetops/assetops.db ".backup '/var/lib/assetops/backups/db_backup.sqlite'"

# Compress backup artifact
tar -czvf /var/lib/assetops/backups/backup_$(date +%Y%m%d).tar.gz /var/lib/assetops/backups/db_backup.sqlite
```

### Restore Database
```bash
# Stop application services
docker compose -f docker/docker-compose.yml stop backend ingestion

# Restore SQLite database
cp /var/lib/assetops/backups/db_backup.sqlite /var/lib/assetops/assetops.db

# Restart services
docker compose -f docker/docker-compose.yml start backend ingestion
```
