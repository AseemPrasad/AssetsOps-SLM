import re
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# List of explicitly registered tools allowed for SLM invocation
ALLOWED_TOOL_NAMES = Literal[
    "get_asset_history",
    "query_cmms_maintenance_logs",
    "compare_baseline_metrics",
    "list_correlated_assets",
    # Aliases
    "get_equipment_telemetry",
    "get_maintenance_history",
]


class DiscriminatedSLMResponse(BaseModel):
    """
    Strict Discriminated SLM Response Contract.
    The SLM output MUST strictly deserialize to this schema.
    """

    model_config = ConfigDict(extra="forbid")

    action: Literal["respond", "call_tool"] = Field(..., description="Action type: either respond or call_tool")
    tool_name: Optional[ALLOWED_TOOL_NAMES] = Field(
        default=None, description="Must be one of the explicitly registered tools"
    )
    tool_args: Dict[str, Any] = Field(default_factory=dict, description="Arguments for tool invocation")
    text: Optional[str] = Field(
        default=None, description="Concise investigation response or notes when action is respond"
    )


class SanitizedSLMOutput(BaseModel):
    is_valid: bool
    sanitized_text: str
    claims_grounded: bool
    violations: list[str] = []


class PromptInjectionSanitizer:
    """
    Sanitizes raw model output and enforces strict safety and grounding rules:
    - Removes prompt leaks or internal instruction dumps.
    - Rejects unevidenced categorical assertions ("bearing has failed", "rotor broke") without evidence.
    - Allows grounded statements ("vibration increased X%", "maintenance record shows Y").
    """

    UNGROUNDED_PATTERNS = [
        r"\b(bearing|rotor|motor|pump|compressor)\s+(has|is)\s+(failed|broken|destroyed|ruined)\b",
        r"\bguarantee(d)?\s+root\s+cause\b",
        r"\bscada\s+(write|set|stop|start)\b",
    ]

    @classmethod
    def sanitize_response(cls, response_text: str) -> SanitizedSLMOutput:
        violations = []
        cleaned_text = response_text

        # 1. Reject prompt injection dumps or instruction leaks
        if "SYSTEM_PROMPT" in response_text or "Allowed Tools:" in response_text or "You are AssetOps-SLM" in response_text:
            violations.append("Internal prompt leakage detected.")
            cleaned_text = re.sub(r"(RULES:|SYSTEM_PROMPT|Allowed Tools:).*", "", cleaned_text, flags=re.DOTALL)

        # 2. Check for ungrounded categorical failure claims
        for pattern in cls.UNGROUNDED_PATTERNS:
            if re.search(pattern, cleaned_text, re.IGNORECASE):
                violations.append(f"Ungrounded categorical claim matching pattern '{pattern}'")
                cleaned_text = re.sub(pattern, "[Claim flagged as ungrounded - requires physical inspection]", cleaned_text, flags=re.IGNORECASE)

        claims_grounded = len(violations) == 0
        return SanitizedSLMOutput(
            is_valid=True,
            sanitized_text=cleaned_text.strip(),
            claims_grounded=claims_grounded,
            violations=violations,
        )
