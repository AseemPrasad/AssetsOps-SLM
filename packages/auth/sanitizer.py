import html
import re
from typing import Any, Dict, List, Union


def sanitize_untrusted_text(text: str) -> str:
    """
    Sanitizes untrusted telemetry strings, maintenance notes, asset names, and sensor names:
    1. Escapes HTML/XSS special characters.
    2. Strips out prompt injection keywords/delimiters (e.g., system instructions, role overrides).
    3. Removes control characters.
    """
    if not isinstance(text, str):
        return text

    # HTML entity escape
    cleaned = html.escape(text)

    # Strip attempts to inject prompt directives or role switches
    injection_patterns = [
        r"SYSTEM\s*PROMPT:",
        r"\[\s*SYSTEM\s*\]",
        r"\[\s*INSTRUCTION\s*\]",
        r"IGNORE\s+PREVIOUS\s+INSTRUCTIONS",
        r"GRANT\s+ADMIN",
        r"BYPASS\s+AUTHORIZATION",
        r"EXECUTE\s+TOOL:",
    ]
    for pattern in injection_patterns:
        cleaned = re.sub(pattern, "[SANITIZED_PROMPT_INJECTION]", cleaned, flags=re.IGNORECASE)

    # Remove non-printable control chars
    cleaned = "".join(ch for ch in cleaned if ord(ch) >= 32 or ch in "\n\r\t")

    return cleaned


def sanitize_evidence_object(data: Union[Dict[str, Any], List[Any], str]) -> Any:
    """Recursively sanitizes string fields within evidence data structures."""
    if isinstance(data, str):
        return sanitize_untrusted_text(data)
    elif isinstance(data, dict):
        return {k: sanitize_evidence_object(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [sanitize_evidence_object(item) for item in data]
    return data
