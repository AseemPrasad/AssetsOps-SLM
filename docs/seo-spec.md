# Structured Evidence Object (SEO) Specification

## 1. Purpose & Scope

The Structured Evidence Object (SEO) is a standardized, self-contained, machine-readable JSON structure encapsulating all empirical telemetry data, statistical baselines, physical spatial context, and maintenance background required for an investigation.

---

## 2. JSON Schema Definition

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "StructuredEvidenceObject",
  "type": "object",
  "required": [
    "seo_id",
    "timestamp",
    "asset",
    "telemetry_evidence",
    "spatial_context",
    "maintenance_history"
  ],
  "properties": {
    "seo_id": { "type": "string", "format": "uuid" },
    "timestamp": { "type": "string", "format": "date-time" },
    "asset": {
      "type": "object",
      "required": ["asset_id", "name", "zone"],
      "properties": {
        "asset_id": { "type": "string" },
        "name": { "type": "string" },
        "zone": { "type": "string" }
      }
    },
    "telemetry_evidence": {
      "type": "object",
      "required": ["time_window_hours", "metrics"],
      "properties": {
        "time_window_hours": { "type": "number" },
        "metrics": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["metric_name", "baseline", "current", "unit", "z_score"],
            "properties": {
              "metric_name": { "type": "string" },
              "baseline": { "type": "number" },
              "current": { "type": "number" },
              "unit": { "type": "string" },
              "z_score": { "type": "number" }
            }
          }
        }
      }
    },
    "spatial_context": {
      "type": "object",
      "required": ["neighbor_assets"],
      "properties": {
        "neighbor_assets": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["asset_id", "status"],
            "properties": {
              "asset_id": { "type": "string" },
              "status": { "type": "string" }
            }
          }
        }
      }
    },
    "maintenance_history": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["work_order_id", "date", "description"],
        "properties": {
          "work_order_id": { "type": "string" },
          "date": { "type": "string" },
          "description": { "type": "string" }
        }
      }
    }
  }
}
```

---

## 3. Guarantees & Constraints

1. **Immutability**: Once generated, an SEO payload receives a SHA-256 fingerprint and cannot be edited.
2. **Completeness**: SLM prompt context must include the SEO or be derived directly from it via tools.
3. **Fallback Ready**: In case of SLM outage, UI renders the raw SEO object directly.
