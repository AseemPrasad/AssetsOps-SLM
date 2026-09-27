# Edge Deployment Specification

## 1. Gateway Deployment Architecture

The edge deployment runs via Docker Compose on an industrial mini-PC (8 vCPU, 16GB RAM target).

```mermaid
graph TD
    Docker[Docker Engine] --> Net1[Isolated Telemetry Network]
    Docker --> Net2[Backend App Network]
    
    Net1 --> Mosquitto[mosquitto:2.0]
    Net1 --> DB[timescale/timescaledb:latest-pg15]
    
    Net2 --> API[backend-api:v1.2.0]
    Net2 --> SLM[ollama/ollama:0.1.30]
    Net2 --> Web[frontend-ui:v1.2.0]
```

---

## 2. Directory & Model Layout

```
/var/lib/assetops/
├── models/
│   ├── active -> /var/lib/assetops/models/v1.0.0
│   ├── fallback -> /var/lib/assetops/models/v0.9.0
│   ├── incoming/
│   └── v1.0.0/
│       ├── model.gguf
│       └── manifest.json
```

---

## 3. Deployment Runbook

```bash
# Clone production stack configuration
git clone https://github.com/assetops/assetops-slm.git /opt/assetops-slm
cd /opt/assetops-slm

# Copy environment variables
cp .env.example .env

# Start stack
docker compose -f docker/docker-compose.yml up -d
```
