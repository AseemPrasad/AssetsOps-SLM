# Enterprise CMMS Integration & Handover Dossier Specification

## 1. Enterprise Maintenance Interfacing (SAP PM & IBM Maximo)

When an industrial asset anomaly is validated by the deterministic SLM, maintenance intervention must be coordinated through the enterprise's existing Computerized Maintenance Management System (CMMS).
AssetOps-SLM implements compliant, schema-validated connectors in `packages/cmms/connectors.py`.

### 1.1 SAP Plant Maintenance (PM) Integration
* **Protocol**: OData REST / BAPI (`BAPI_ALM_ORDER_MAINTAIN`).
* **Order Types**:
  - `PM01`: Internal corrective maintenance.
  - `PM02`: External contractor maintenance.
* **Payload Generation**:
  - Automatically translates plant zones to SAP **Functional Locations** (e.g. `PLANT-REFINERY/UNIT-CRACKER/ZONE-BAY4`).
  - Limits short text descriptions to SAP's standard 40-character maximum (`ShortText`).
  - Converts priority values (`EMERGENCY` -> `1`, `HIGH` -> `2`, `MEDIUM` -> `3`, `ROUTINE` -> `4`).
  - Attaches deterministic evidence and recommended interventions into the SAP order `LongText`.

### 1.2 IBM Maximo Asset Management Integration
* **Protocol**: OSLC (Open Services for Lifecycle Collaboration) REST API.
* **Work Order Status**:
  - Generated orders default strictly to status `WAPPR` (Waiting for Approval) or `APPR` (Approved).
  - Work type defaults to `CM` (Corrective Maintenance).
  - Carries the affected component, estimated craft hours, and technician requirements.

---

## 2. Reliable Outbox Sync & Edge Buffer Architecture

In plant environments, the wide-area network (WAN) connecting the Level 3 DMZ to corporate ERP cloud systems frequently drops or experiences maintenance windows.

```
+-------------------------------------------------------------------------------+
|                            WORK ORDER DRAFT CREATION                          |
+-------------------------------------------------------------------------------+
                                       |
                                       v
                     Is Corporate CMMS Endpoint Reachable?
                     |                                   |
                    YES                                  NO
                     |                                   |
                     v                                   v
+----------------------------------------+ +------------------------------------+
| DIRECT ENTERPRISE DISPATCH             | | LOCAL EDGE BUFFER (OFFLINE-FIRST)  |
| * HTTP POST with Bearer Token / API Key| | * Writes to local SQLite/Postgres  |
| * Timeout: 5.0 seconds                 | | * Status: QUEUED_FOR_OUTBOX_SYNC   |
| * Returns External Order ID (SAP/Maximo| | * Zero Data Loss Guarantee        |
+----------------------------------------+ +-----------------+------------------+
                                                             |
                                                             | (Network Restored)
                                                             v
                                           +------------------------------------+
                                           | BACKGROUND OUTBOX FLUSHER WORKER   |
                                           | * Exponential Backoff with Jitter  |
                                           | * Flushes buffered queue in order  |
                                           +------------------------------------+
```

---

## 3. Shift Handover Dossier Engine (`apps/reporting/shift_dossier.py`)

At industrial shift changes (e.g. Day Shift 07:00 - 19:00 to Night Shift 19:00 - 07:00), cross-shift communication failures represent the highest operational risk for unnoticed equipment degradation.

The Shift Handover Dossier generator compiles:
1. **Executive Operational Score**: Aggregate plant health score (0-100%).
2. **Critical Machinery Degradation Velocity**: Tracks whether vibration or temperature trends are accelerating over the shift.
3. **Pending Dispatched Work Orders**: Displays open orders requiring mechanical or electrical trade craft.
4. **Export Formats**:
   - Machine-readable JSON for integration into plant data historians.
   - Self-contained, responsive HTML/CSS formatted for standard industrial A4/Letter printouts or ruggedized tablet displays.
