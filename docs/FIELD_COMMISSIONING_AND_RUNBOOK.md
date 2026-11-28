# Field Commissioning & Industrial Edge Runbook

## 1. Day-1 Edge Hardware Commissioning

This runbook specifies the step-by-step procedures for deploying AssetOps-SLM on an on-premise Industrial PC (IPC) in a plant control cabinet.

### 1.1 Hardware Specifications Checklist
* **Form Factor**: DIN-rail or 19" Rack-mount Industrial PC (e.g. Advantech UNO, Moxa MC-1200, Siemens Microbox IPC427E, or Dell Edge Gateway 5200).
* **Operating System**: Ubuntu Core / Ubuntu Server 22.04 LTS (Kernel 5.15+ with real-time PREEMPT_RT patch recommended for high-frequency DSP).
* **Dual Physical Network Interfaces (NICs)**:
  - `NIC 1` (`eth0`): Connected to Level 2 OT Plant Switch (Private Subnet, No Default Gateway).
  - `NIC 2` (`eth1`): Connected to Level 3.5 Operations DMZ (VLAN routed to Corporate ERP / Web UI).

---

## 2. Commissioning Step-by-Step

### Step 1: Clone and Provision Dependencies
```bash
git clone https://github.com/organization/AssetOps-SLM.git /opt/assetops-slm
cd /opt/assetops-slm
```

### Step 2: Generate Plant PKI Mutual TLS Certificates
Execute the automated PKI generation script to create the plant's internal root CA and service certificates:
```bash
python3 scripts/generate_plant_certs.py
```
This produces:
* `deployment/docker/certs/ca.crt` (Plant Root CA certificate)
* `deployment/docker/certs/broker.crt` & `broker.key` (Mosquitto MQTTS certificate)
* `deployment/docker/certs/client.crt` & `client.key` (Mutual TLS client certificate for Edge Ingestion)

### Step 3: Rotate to Production Cryptographic Secrets
Replace development secrets with high-entropy 384-bit cryptographic tokens:
```bash
python3 scripts/rotate_secrets.py
```
Verify that `.env` contains:
```ini
ENVIRONMENT=production
DEBUG=false
SECRET_KEY=<GENERATED_CRYPTOGRAPHIC_SECRET>
```

### Step 4: Configure Enterprise CMMS Credentials (Optional)
If connecting to plant SAP PM or IBM Maximo:
```ini
CMMS_ACTIVE_SYSTEM=SAP_PM
SAP_PM_ENDPOINT=https://sap-gateway.plant.corp/odata/v2/PM_ORDERS
SAP_PM_API_KEY=<SERVICE_ACCOUNT_BEARER_TOKEN>
```
*(If unconfigured, the system automatically defaults to `LOCAL_EDGE_BUFFER` with zero errors).*

### Step 5: Launch Hardened Edge Containers
```bash
docker compose -f deployment/docker/docker-compose.edge.yml up -d
```

### Step 6: Pre-Warm and Benchmark Local Quantized Model
```bash
python3 scripts/setup_edge_runtime.py
```
Ensure that token latency is within the real-time threshold (< 2500ms).

### Step 7: Execute Pre-Flight Production Readiness Verifier
```bash
python3 scripts/verify_production_readiness.py
```
All 4 Operational Gates must return `[✔]`.

---

## 3. Maintenance, Backup & Disaster Recovery

### 3.1 SQLite WAL Database Backup (Zero-Downtime Hot Backup)
Never copy `assetops_slm.db` directly while the process is writing. Instead, use the SQLite Online Backup API:
```bash
sqlite3 assetops_slm.db ".backup '/opt/backups/assetops_slm_$(date +%Y%m%d_%H%M%S).db'"
```

### 3.2 Audit Log Integrity Verification
To verify that no audit records have been tampered with or modified:
```bash
python3 -c "
import asyncio
from database.connection import AsyncSessionLocal
from packages.audit.audit_logger import AuditLogger

async def check():
    async with AsyncSessionLocal() as session:
        tampered = await AuditLogger.verify_chain_integrity(session)
        print('Audit Chain Compromised:', tampered)

asyncio.run(check())
"
```
If `tampered == False`, the SHA-256 cryptographic chain of custody is 100% intact.
