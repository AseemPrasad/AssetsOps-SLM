# AssetOps-SLM: Industrial Anomaly Investigation Engine

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-green.svg)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-blue.svg)](https://react.dev)
[![Docker](https://img.shields.io/badge/Docker-Compose-cyan.svg)](https://docker.com)

**AssetOps-SLM** is an Industrial Anomaly Investigation Engine designed for edge deployment. It connects deterministic industrial telemetry to scikit-learn anomaly detection, versioned Structured Evidence Objects (SEO), and a constrained Small Language Model (SLM) tool-calling engine.

---

## Core Architectural Principle

> **Industrial Telemetry → Deterministic Anomaly Detection → Structured Evidence Object (SEO) → Deterministic Tool Layer → Constrained Local SLM → Professional Investigation Interface**

The SLM is **NOT** the source of truth. The SLM is an untrusted intent/interpretation layer. It cannot directly query the database, execute arbitrary Python/SQL, access SCADA write operations, modify machine setpoints, or fabricate measurements.

---

## Technical Features

1. **Deterministic Telemetry Simulator**: Multi-sensor time series generation (`PUMP-101`, `TURBINE-202`, `COMPRESSOR-303`) with inject-able anomaly regimes (`BEARING_DEGRADATION`, `CAVITATION`, `THERMAL_RUNAWAY`).
2. **MQTT & OPC-UA/Modbus Read-Only Boundary**: Async MQTT ingestion and strict read-only protocol boundary enforcing prohibition of SCADA/PLC write operations (`ProtocolAccessDeniedError`).
3. **Deterministic Anomaly Detection**: Z-score thresholding, scikit-learn IsolationForest, and ISO 10816 vibration rules with uncalibrated score labeling (`is_calibrated=False`).
4. **Structured Evidence Object (SEO v1.0.0)**: Immutable, versioned evidence payload containing telemetry snapshots, statistical metrics, candidate rules, and operational state.
5. **Deterministic Investigation Tools**: Safe Pydantic-validated tools with strict argument validation (`extra="forbid"`), row caps, and RBAC permission enforcers.
6. **Constrained SLM Engine & Fail-Closed Fallback**: Provider abstraction (`Mock`, `Ollama`, `OpenAI-compatible`) bounded by max 3 tool calls. Automatically falls back to direct deterministic evidence if SLM fails, times out, or violates schemas.
7. **Tamper-Evident Audit Trail**: Append-only audit table with cryptographic SHA-256 block chaining and verification API.
8. **React + TypeScript + Vite PWA UI**: Modern industrial dark theme dashboard featuring telemetry charts, SEO inspector, SLM investigation chat, audit verifier, and fleet management controls.
9. **Edge Deployment**: Docker Compose environment using pinned image tags (`timescale/timescaledb:2.14.2-pg16`, `eclipse-mosquitto:2.0.18`).

---

## Quickstart & Local Setup

### 1. Run Backend Locally
```bash
# Install backend dependencies
pip install -r backend/requirements.txt

# Run pytest suite
python -m pytest backend/tests/test_all_components.py

# Launch FastAPI backend server
uvicorn backend.app.main:app --reload --port 8000
```

### 2. Run Frontend Locally
```bash
cd frontend
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

---

## Edge Docker Deployment
```bash
docker-compose -f docker/docker-compose.yml up --build -d
```
- **Frontend Dashboard**: `http://localhost:3000`
- **FastAPI API Documentation**: `http://localhost:8000/docs`
- **MQTT Broker**: `localhost:1883`

---

## Testing & Verification Commands

```bash
# Run pytest test suite
python -m pytest backend/tests/test_all_components.py -v
```

---

## Security & Fail-Closed Invariants

- **No Write Operations**: Protocol adapters explicitly raise `ProtocolAccessDeniedError` if write operations or SCADA setpoint modifications are attempted.
- **Fail-Closed Fallback**: Bypasses SLM generation and exposes raw deterministic SEO evidence whenever SLM parsing, tool resolution, schema validation, authorization, or latency check fails.
- **Tamper-Evident Audit Chaining**: Every investigation step is appended to an immutable audit chain hashed via SHA-256 (`current_hash = SHA256(prev_hash + log_payload)`).
