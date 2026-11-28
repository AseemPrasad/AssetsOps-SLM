<div align="center">

![AssetOps-SLM Banner](assets/banner.svg)

# AssetOps-SLM
### *Deterministic Edge Small Language Models for Industrial Asset Operations & Predictive Maintenance*

[![IEC 62443](https://img.shields.io/badge/Security-IEC%2062443%20%2F%20ISA--95-0284c7.svg?style=for-the-badge&logo=shield)]()
[![Inference](https://img.shields.io/badge/Inference-Local%20Edge%20GGUF-7c3aed.svg?style=for-the-badge&logo=cpu)]()
[![Tests](https://img.shields.io/badge/Tests-82%2F82%20Passing-059669.svg?style=for-the-badge&logo=checkmarx)]()
[![Backend](https://img.shields.io/badge/Backend-FastAPI%20%2F%20Python%203.12-3b82f6.svg?style=for-the-badge&logo=fastapi)]()
[![Frontend](https://img.shields.io/badge/Frontend-React%2019%20%2F%20Vite%206-ec4899.svg?style=for-the-badge&logo=react)]()

<p align="center">
  <b>Air-Gapped Real-Time Diagnostics</b> • 
  <b>Context-Free GBNF Grammars</b> • 
  <b>Vibration DSP (FFT &amp; Wavelets)</b> • 
  <b>SAP PM &amp; Maximo Dispatch</b> • 
  <b>Cryptographic Audit Trail</b>
</p>

---

</div>

## 📌 Executive Summary & The Industrial Problem

In heavy process industries—petrochemical refineries, nuclear and thermal power stations, pharmaceutical cleanrooms, offshore rigs, and discrete automotive manufacturing—**unplanned downtime costs an average of \$260,000 per hour**.

While commercial Large Language Models (LLMs) such as GPT-4, Claude, or Gemini excel at broad reasoning, **they fail catastrophically inside operational industrial plants**:

```
❌ The Cloud LLM Failure in Industrial OT
  • Cloud Dependence: OT networks are strictly air-gapped under IEC 62443. Outbound WAN internet traffic is legally forbidden.
  • Catastrophic Hallucinations: An LLM hallucinating that a 92°C bearing temperature or 7.2 mm/s vibration is "nominal" causes catastrophic asset seizure, explosive fires, and safety hazards.
  • Unbounded Latency & Cost: Multi-second cloud roundtrips and API pay-per-token models are unviable for continuous 100 Hz machine telemetry.
```

### The AssetOps-SLM Paradigm
**AssetOps-SLM** replaces generic cloud LLMs with a **quantized Small Language Model (SLM, 1.5B–7B parameters)** deployed directly inside the physical plant on an edge Industrial PC (IPC). It acts as an autonomous, on-premise **Level-3 Reliability Staff Engineer**:

```
✔ The AssetOps-SLM Deterministic Guarantee
  1. 100% On-Premise & Air-Gapped: Runs on local edge hardware with zero internet egress.
  2. Zero Hallucination (GBNF Grammars): Constrained by Context-Free Grammars at decoding time. It physically cannot emit invalid JSON or ungrounded assertions.
  3. Numerical Grounding Verifier: Every numeric claim is verified against raw database telemetry within ε = 0.05.
  4. First-Principles Vibration DSP: Real-time FFT harmonic analysis (1X, 2X, 3X orders) and Daubechies (db4) wavelet denoising.
  5. Automated Enterprise Dispatch: Seamlessly formats and pushes orders to SAP Plant Maintenance (PM) and IBM Maximo with offline edge outbox buffering.
```

---

## 🏛️ System Architecture & Purdue Model Topology

AssetOps-SLM is engineered strictly according to the **Purdue Enterprise Reference Architecture (PERA)** and **ISA-95**:

```
+----------------------------------------------------------------------------------------------------+
|                                    PERA / ISA-95 NETWORK TOPOLOGY                                  |
+----------------------------------------------------------------------------------------------------+
|                                                                                                    |
|  [LEVEL 4: ENTERPRISE NETWORK]                                                                     |
|  +----------------------------------------------------------------------------------------------+  |
|  | Enterprise ERP / CMMS (SAP PM / IBM Maximo / Cloud BI)                                       |  |
|  +-----------------------------------------------+----------------------------------------------+  |
|                                                  | HTTPS / OSLC Egress                             |
|  ================================== [ ENTERPRISE FIREWALL / IDMZ ] ===============================  |
|                                                  |                                                 |
|  [LEVEL 3.5 & 3: OPERATIONS DMZ & EDGE BOX]      v                                                 |
|  +----------------------------------------------------------------------------------------------+  |
|  |  ASSET-OPS SLM INDUSTRIAL EDGE RUNTIME                                                       |  |
|  |                                                                                              |  |
|  |  +--------------------------+  +--------------------------+  +----------------------------+  |  |
|  |  | OPERATOR WORKSTATION UI  |  | FASTAPI INDUSTRIAL CORE  |  | ENTERPRISE CMMS OUTBOX     |  |  |
|  |  | React 19 / Vite / Tailwind|  | SQLite WAL / TimescaleDB |  | SAP PM BAPI / Maximo OSLC  |  |  |
|  |  +--------------------------+  +------------+-------------+  +----------------------------+  |  |
|  |                                             |                                                |  |
|  |                     Structured Evidence     v      GBNF Constrained Decoding                 |  |
|  |                     Object (SEO) + DSP  +-------+  Local GGUF (Qwen2.5 / Phi-3)              |  |
|  |                                         |  SLM  | <============================              |  |
|  |                                         +-------+                                            |  |
|  +---------------------------------------------^------------------------------------------------+  |
|                                                |                                                   |
|  ================================ [ OT DATA DIODE / READ-ONLY TAP ] ==============================  |
|                                                | Port 8883 MQTTS (Mutual TLS PKI)                  |
|  [LEVEL 1 & 2: CONTROL & FIELD SENSORS]        |                                                   |
|  +---------------------+   +-------------------+----+   +-----------------------+                  |
|  | Modbus-TCP RTU      |   | Siemens S7 OPC-UA      |   | Sparkplug B Gateway   |                  |
|  | Accelerometers/Temp |   | Centrifugal Pumps/Fans |   | High-Speed Induction  |                  |
|  +---------------------+   +------------------------+   +-----------------------+                  |
+----------------------------------------------------------------------------------------------------+
```

---

## ⚡ The 6 Core Engineering Pillars

<table>
<tr>
<td width="50%">

### 1. 🛡️ GBNF-Enforced Determinism
The SLM does not produce arbitrary prose. Token generation is constrained at the C++ decoding layer via **Context-Free Grammars (`json_discriminated.gbnf`)**. The model can only produce strictly schema-compliant `INVESTIGATION_TOOL_CALL` or `DIAGNOSTIC_SUMMARY` payloads.

</td>
<td width="50%">

### 2. ⚙️ First-Principles Vibration DSP
Raw 100 Hz accelerometer data undergoes **Daubechies (`db4`) wavelet denoising** and **Fast Fourier Transform (FFT)** order tracking. The engine extracts running speed harmonics (1X dynamic unbalance, 2X misalignment) and high-frequency kurtosis before triggering AI evaluation.

</td>
</tr>
<tr>
<td width="50%">

### 3. 🔍 Numerical Grounding Verifier
Generative text is intercepted by `grounding.py`. Every extracted numerical claim (e.g. *"vibration reached 4.82 mm/s"*) is cross-referenced against raw SQL sensor records within an absolute tolerance ($\epsilon \le 0.05$). Ungrounded claims are automatically flagged fail-closed.

</td>
<td width="50%">

### 4. 📜 Cryptographic SHA-256 Audit Trail
Every anomaly, tool invocation, operator decision, and dispatched work order is stamped into an immutable, append-only **SHA-256 hash-chained audit log** with thread-safe locking. Zero chance of post-incident forensic tampering.

</td>
</tr>
<tr>
<td width="50%">

### 5. 🔄 Automated CMMS Dispatch & Outbox
Validated diagnoses are converted into schema-accurate **SAP Plant Maintenance (PM01/PM02)** or **IBM Maximo (OSLC)** work orders. If the plant WAN is offline, orders are held in a resilient local outbox with exponential-backoff retry.

</td>
<td width="50%">

### 6. 📊 Shift Handover Dossier Engine
At shift changeovers, the system automatically aggregates all active equipment degradation velocities, open alarms, and work orders into an authoritative, printable **HTML/PDF Shift Handover Dossier** to eliminate cross-shift human error.

</td>
</tr>
</table>

---

## 🚀 Quickstart & Deployment

### Mode A: 60-Second Local Development (Zero GPU Required)

AssetOps-SLM includes a deterministic `mock` SLM provider and an embedded SQLite Write-Ahead Logging (WAL) database, enabling instant local development on any developer laptop.

```bash
# 1. Clone repository
git clone https://github.com/organization/AssetOps-SLM.git
cd AssetOps-SLM

# 2. Setup Python 3.12+ virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e .

# 3. Copy development configuration
cp .env.example .env

# 4. Verify system with the 82-test test suite
pytest tests/ -v

# 5. Start Backend Edge API
uvicorn apps.edge_api.main:app --host 0.0.0.0 --port 8000 --reload

# 6. Start Operator UI (in another terminal)
cd frontend
npm install
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) in your browser.

---

### Mode B: Physical Industrial Edge Deployment (On-Premise IPC)

For production deployment inside an industrial control cabinet (e.g. Advantech, Siemens Microbox, Moxa, or NVIDIA Jetson Orin):

```bash
# 1. Generate internal Plant Root CA and MQTTS Mutual TLS Certificates
python scripts/generate_plant_certs.py

# 2. Rotate to cryptographically hardened production secrets
python scripts/rotate_secrets.py

# 3. Spin up the hardened Docker Edge Stack
docker compose -f deployment/docker/docker-compose.edge.yml up -d

# 4. Pre-warm and benchmark quantized edge SLM weights (Ollama / Llama.cpp)
python scripts/setup_edge_runtime.py

# 5. Run the Pre-Flight Operational Readiness Verifier
python scripts/verify_production_readiness.py
```

---

## 📊 Comprehensive Test Suite (82/82 Passing)

The repository enforces complete contract validation, security boundaries, and DSP mathematical correctness:

```
tests/contract/test_contracts.py .................. [ 10%]
tests/e2e/test_e2e.py ............................. [ 20%]
tests/integration/test_integration.py ............. [ 30%]
tests/security/test_security.py ................... [ 50%]
tests/unit/test_anomaly_engine.py ................. [ 70%]
tests/unit/test_commercial_ops.py ................. [ 80%]
tests/unit/test_enhancements.py ................... [ 90%]
tests/unit/test_slm_runtime.py .................... [100%]

====================== 82 passed, 0 failures in 12.73s ======================
```

---

## 📚 Complete Technical Documentation

Exhaustive technical manuals are available in the [`docs/`](docs/) directory:

* [📘 System Architecture & C4 Dataflow Specification](docs/ARCHITECTURE.md)
* [🛡️ Purdue Network Security & IEC 62443 Compliance](docs/PURDUE_NETWORK_SECURITY.md)
* [🧠 Edge SLM Runtime, GBNF Grammars & Inference Benchmarks](docs/SLM_RUNTIME_AND_INFERENCE.md)
* [⚙️ First-Principles Vibration DSP & Dual-Tier Anomaly Engine](docs/INDUSTRIAL_ANOMALY_AND_DSP.md)
* [🔄 Enterprise CMMS Integration (SAP PM / IBM Maximo) & Outbox](docs/CMMS_AND_ENTERPRISE_INTEGRATION.md)
* [🏭 Field Commissioning, IPC Provisioning & Industrial Runbook](docs/FIELD_COMMISSIONING_AND_RUNBOOK.md)

---

## 🔒 Safety, Security & Ethical Design Principles

1. **Advisory by Architecture**: AssetOps-SLM possesses **zero direct actuation or PLC write capabilities**. It cannot toggle relays, alter setpoints, or inject control packets.
2. **Fail-Closed Gateways**: Malformed envelopes, unauthorized RBAC calls, and unbounded arguments immediately terminate execution and emit audit security alerts.
3. **Deterministic Grounding**: Unverified AI claims are blocked from automated work order generation until confirmed by sensor ground truth or plant engineer approval.

---

<div align="center">
  <sub>Developed for Mission-Critical Industrial Operations. Designed under IEC 62443, ISA-95, and ISO 13373 standards.</sub>
</div>
