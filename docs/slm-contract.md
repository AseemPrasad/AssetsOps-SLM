# SLM Contract Specification

## 1. Interaction Contract

The Small Language Model (SLM) operates strictly as an evidence-bound natural language synthesizer.

```mermaid
graph TD
    UserQuery[User Inquiry] --> SystemPrompt[System Prompt + SEO Evidence + Tool Specs]
    SystemPrompt --> SLM[SLM Engine Execution]
    SLM --> StructuredOutput[JSON Output Schema]
    StructuredOutput --> Validation{Schema Valid & Grounded?}
    Validation -->|Yes| UI[Render to Workspace]
    Validation -->|No| Fallback[Trigger Fallback Structured Evidence View]
```

---

## 2. Input/Output JSON Specification

### Request Payload to SLM
```json
{
  "system_prompt": "You are AssetOps-SLM... Answer strictly using provided tool evidence.",
  "user_query": "What's changed on compressor 4?",
  "available_tools": ["get_asset_baseline_deviation"],
  "seo_context_id": "seo-comp4-20260928-001"
}
```

### Expected SLM Output Payload
```json
{
  "tool_calls": [
    {
      "tool_name": "get_asset_baseline_deviation",
      "arguments": { "asset_id": "compressor-04" }
    }
  ],
  "thought_process": "Checking vibration and current baseline deviations for compressor 4.",
  "final_response": {
    "summary": "Compressor 04 shows significant vibration elevation (+31%) alongside current draw increase (+18%).",
    "evidence_references": ["vibration_mm_s", "current_amps"],
    "recommended_actions": ["Inspect drive coupling", "Check bearing lubrication"]
  }
}
```

---

## 3. Strict Rules & Fallback Triggers

- **Grounding Rule**: Every claim in `final_response` must cite a field in `evidence_references`.
- **Hallucination Prevention**: If a required metric is missing from tool output, SLM must declare "Insufficient evidence".
- **Outage Fallback**: If SLM times out (> 2.5s) or returns malformed JSON, backend returns raw SEO layout.
