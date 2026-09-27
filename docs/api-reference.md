# API Reference Specification

## Endpoints

### 1. Ingest Telemetry
`POST /api/telemetry/ingest`
- **Request**:
  ```json
  {
    "timestamp": "2026-09-28T01:00:00Z",
    "asset_id": "compressor-04",
    "metrics": { "vibration_mm_s": 4.2, "current_amps": 142.5, "temperature_c": 78.3 }
  }
  ```
- **Response**: `202 Accepted` -> `{ "status": "ingested", "event_id": "evt-123" }`

---

### 2. Get Asset Detail
`GET /api/assets/{asset_id}`
- **Response**: `200 OK`
  ```json
  {
    "asset_id": "compressor-04",
    "status": "ANOMALOUS",
    "current_telemetry": { "vibration": 4.2, "current": 142.5 },
    "baseline": { "vibration": 3.2, "current": 120.0 }
  }
  ```

---

### 3. Trigger Investigation
`POST /api/investigate`
- **Request**:
  ```json
  {
    "asset_id": "compressor-04",
    "query": "What's changed on compressor 4?"
  }
  ```
- **Response**: `200 OK`
  ```json
  {
    "investigation_id": "inv-998",
    "query": "What's changed on compressor 4?",
    "tool_calls": ["get_asset_baseline_deviation"],
    "response": "Compressor 04 vibration is up by 31% over baseline.",
    "evidence": { "vibration_delta": "+31%", "current_delta": "+18%" },
    "audit_id": "aud-88712"
  }
  ```

---

### 4. Fetch Audit Trail
`GET /api/audit/records?asset_id=compressor-04`
- **Response**: `200 OK` -> Returns ordered audit chain entries.
