# ISA-95 & Purdue Enterprise Reference Architecture (PERA) Security Specification

## 1. Physical & Architectural Boundary

AssetOps-SLM operates at the convergence boundary between **Operational Technology (OT)** and **Information Technology (IT)**.
To comply with **IEC 62443** and the **Purdue Model**, network interfaces must be strictly segmented.

```
+-------------------------------------------------------------------------+
| Level 4: Enterprise Network (ERP / SAP PM / IBM Maximo / Cloud BI)      |
+-------------------------------------------------------------------------+
                                    |
                    [ Enterprise Firewall / Reverse Proxy ]
                                    |
+-------------------------------------------------------------------------+
| Level 3.5: Industrial DMZ (IDMZ)                                        |
|  - AssetOps-SLM Edge API (Port 8000 / HTTPS)                            |
|  - Web UI (Port 3000 / HTTPS)                                           |
|  - CMMS Egress Sync Outbox (TLS 1.3 to SAP / Maximo)                     |
+-------------------------------------------------------------------------+
                                    |
                    [ Industrial Firewall / Data Diode ]
                                    |
+-------------------------------------------------------------------------+
| Level 3: Manufacturing Operations & Control (Edge Box Internal)         |
|  - Time-series Ingestion Service (MQTT Subscriber / OPC-UA Client)      |
|  - SQLite / TimescaleDB Local Buffer                                    |
|  - Local Edge SLM Runtime (Ollama / GGUF on loopback:11434)              |
+-------------------------------------------------------------------------+
                                    |
                    [ OT Gateway / Read-Only Telemetry Tap ]
                                    |
+-------------------------------------------------------------------------+
| Level 1 & 2: Control & Direct Process Monitoring                         |
|  - Programmable Logic Controllers (PLCs: Allen-Bradley, Siemens S7)     |
|  - Accelerometers, RTDs, Pressure Transducers                           |
+-------------------------------------------------------------------------+
```

---

## 2. Mandatory Network Rules

1. **No Inbound Routing from Level 4 directly to Level 1/2**:
   - The edge box must **never** bridge or forward packets between the enterprise NIC and the machine PLC NIC.
2. **Dual-Homed Network Interface Isolation**:
   - `eth0` (OT Telemetry): Bound exclusively to `ot_telemetry_net` (internal, no default gateway to the Internet).
   - `eth1` (IT / Corporate Egress): Bound to `enterprise_egress_net` for CMMS outbox dispatch and plant operator web UI access.
3. **MQTTS with Mutual TLS (Port 8883)**:
   - Plaintext MQTT on port 1883 is forbidden across plant Ethernet switches.
   - All edge devices and microservices must authenticate via PKI x509 client certificates signed by the internal Plant Root CA (`deployment/docker/certs/ca.crt`).
4. **Local Edge SLM Confinement**:
   - The LLM / SLM inference engine (`ollama`/`llama.cpp`) binds exclusively to the local edge loopback or the internal Docker network. It must **never** be exposed on external ports.
