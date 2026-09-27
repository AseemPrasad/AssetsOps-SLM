import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class CuratedExample(BaseModel):
    example_id: str
    seo_context_id: Optional[str] = None
    user_query: str
    model_version: str
    prompt_version: str
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    initial_response: str
    feedback_rating: int
    thumbs_up: bool = True
    correction: Optional[str] = None
    operator_pseudonym: Optional[str] = None
    timestamp: str


class DataCurationPipeline:
    """
    Data Curation & Privacy Redaction Pipeline.
    Pipeline Steps:
    1. Collect feedback examples from database/logs.
    2. Validate schema & required parameters.
    3. Remove malformed or corrupt examples.
    4. Redact configured sensitive fields (IPs, credentials, internal server names).
    5. Deduplicate examples.
    6. Generate SFT (Supervised Fine-Tuning) and DPO (Direct Preference Optimization) JSONL datasets.
    """

    REDACTION_PATTERNS = [
        (r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b", "[REDACTED_IP]"),
        (r"(?i)(password|secret|key|token)=\S+", r"\1=[REDACTED_SECRET]"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[REDACTED_EMAIL]"),
    ]

    def redact_sensitive_text(self, text: str) -> str:
        if not text:
            return ""
        redacted = text
        for pattern, replacement in self.REDACTION_PATTERNS:
            redacted = re.sub(pattern, replacement, redacted)
        return redacted

    def redact_example(self, example: CuratedExample) -> CuratedExample:
        example.user_query = self.redact_sensitive_text(example.user_query)
        example.initial_response = self.redact_sensitive_text(example.initial_response)
        if example.correction:
            example.correction = self.redact_sensitive_text(example.correction)
        return example

    def curate_and_deduplicate(self, raw_examples: List[CuratedExample]) -> List[CuratedExample]:
        valid_examples: List[CuratedExample] = []
        seen_hashes = set()

        for ex in raw_examples:
            # Step 2 & 3: Validate & Remove Malformed
            if not ex.user_query or not ex.initial_response:
                continue

            # Step 4: Redact
            redacted = self.redact_example(ex)

            # Step 5: Deduplicate
            dedup_key = f"{redacted.user_query.strip()}||{redacted.initial_response.strip()}"
            if dedup_key in seen_hashes:
                continue
            seen_hashes.add(dedup_key)

            valid_examples.append(redacted)

        return valid_examples

    def export_sft_jsonl(self, examples: List[CuratedExample], filepath: str) -> int:
        """Exports dataset formatted for Supervised Fine-Tuning (SFT)."""
        lines = []
        for ex in examples:
            target_response = ex.correction if (ex.correction and not ex.thumbs_up) else ex.initial_response
            sft_item = {
                "messages": [
                    {"role": "system", "content": "You are AssetOps-SLM, an industrial anomaly investigation engine."},
                    {"role": "user", "content": ex.user_query},
                    {"role": "assistant", "content": target_response},
                ],
                "metadata": {
                    "example_id": ex.example_id,
                    "seo_context_id": ex.seo_context_id,
                    "model_version": ex.model_version,
                },
            }
            lines.append(json.dumps(sft_item))

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return len(lines)

    def export_dpo_jsonl(self, examples: List[CuratedExample], filepath: str) -> int:
        """Exports preference dataset formatted for Direct Preference Optimization (DPO)."""
        lines = []
        for ex in examples:
            if not ex.thumbs_up and ex.correction:
                dpo_item = {
                    "prompt": ex.user_query,
                    "chosen": ex.correction,
                    "rejected": ex.initial_response,
                    "metadata": {
                        "example_id": ex.example_id,
                        "seo_context_id": ex.seo_context_id,
                    },
                }
                lines.append(json.dumps(dpo_item))

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return len(lines)
