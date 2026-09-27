import json
import httpx
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from backend.app.core.config import settings
from backend.app.core.errors import SLMLatencyExceededError, ModelHealthCheckError

class BaseSLMProvider(ABC):
    """Abstract provider for local/edge Small Language Models (SLM)."""

    @abstractmethod
    async def generate(self, prompt: str, system_prompt: str) -> str:
        """Generate raw text response from SLM."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if SLM endpoint is responsive and healthy."""
        pass

class MockSLMProvider(BaseSLMProvider):
    """
    Deterministic Mock SLM Provider for offline / zero-GPU local development.
    Parses user queries and deterministically proposes valid tools or synthesizes responses.
    """
    async def health_check(self) -> bool:
        return True

    async def generate(self, prompt: str, system_prompt: str) -> str:
        lower_prompt = prompt.lower()

        # Check if model should propose a tool call
        if "telemetry" in lower_prompt or "vibration" in lower_prompt or "temperature" in lower_prompt:
            if "tool_result:" not in lower_prompt:
                # Propose telemetry tool call
                return json.dumps({
                    "type": "tool_call",
                    "tool_name": "get_equipment_telemetry",
                    "tool_args": {
                        "equipment_id": "PUMP-101",
                        "minutes_back": 60,
                        "max_rows": 10
                    }
                })
        elif "maintenance" in lower_prompt or "repaired" in lower_prompt:
            if "tool_result:" not in lower_prompt:
                return json.dumps({
                    "type": "tool_call",
                    "tool_name": "get_maintenance_history",
                    "tool_args": {
                        "equipment_id": "PUMP-101",
                        "limit": 5
                    }
                })

        # Final response synthesis adhering strictly to OBSERVED / DERIVED / HYPOTHESIZED format
        return """### OBSERVED TELEMETRY & EVIDENCE
- Equipment ID: PUMP-101 (Centrifugal Pump)
- Metric 'vibration_rms' current value is 7.42 mm/s (mean: 1.85 mm/s, baseline std: 0.05 mm/s).
- Metric 'bearing_temperature' current value is 68.5 °C (mean: 45.2 °C).
- Deterministic Z-score anomaly detected (severity: HIGH, score: 4.82, algorithm: RollingZScore).

### DERIVED MATHEMATICAL METRICS
- Vibration delta from baseline: +5.57 mm/s (301% increase).
- Bearing temperature rate of change: +23.3 °C over the 30-minute window.

### HYPOTHESIZED INTERPRETATIONS (REQUIRES HUMAN VERIFICATION)
- Hypothesis 1: Physical bearing raceway degradation or lubrication breakdown may be occurring based on correlated vibration and thermal elevation.
- Action Required: Field inspection by reliability technician recommended.

*Note: As per safety policy, this system cannot execute SCADA actions or guarantee root causes without physical inspection.*"""

class OllamaSLMProvider(BaseSLMProvider):
    """Ollama API provider abstraction."""
    def __init__(self, base_url: str = settings.SLM_BASE_URL, model_name: str = settings.SLM_MODEL_NAME):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.get(f"{self.base_url}/api/tags")
                return res.status_code == 200
        except Exception:
            return False

    async def generate(self, prompt: str, system_prompt: str) -> str:
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "options": {
                "num_predict": settings.MAX_SLM_GENERATION_TOKENS,
                "temperature": 0.1
            }
        }
        try:
            async with httpx.AsyncClient(timeout=settings.SLM_TIMEOUT_SECONDS) as client:
                res = await client.post(url, json=payload)
                if res.status_code != 200:
                    raise ModelHealthCheckError(f"Ollama returned HTTP {res.status_code}: {res.text}")
                data = res.json()
                return data.get("response", "")
        except httpx.TimeoutException:
            raise SLMLatencyExceededError(f"Ollama generation timed out after {settings.SLM_TIMEOUT_SECONDS}s")
        except Exception as e:
            raise ModelHealthCheckError(f"Failed to communicate with Ollama: {e}")

class OpenAISLMProvider(BaseSLMProvider):
    """OpenAI-compatible local server provider (llama.cpp / vLLM / LocalAI)."""
    def __init__(self, base_url: str = settings.SLM_BASE_URL, model_name: str = settings.SLM_MODEL_NAME, api_key: str = settings.SLM_API_KEY):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.api_key = api_key or "sk-dummy"

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.get(f"{self.base_url}/v1/models")
                return res.status_code == 200
        except Exception:
            return False

    async def generate(self, prompt: str, system_prompt: str) -> str:
        url = f"{self.base_url}/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": settings.MAX_SLM_GENERATION_TOKENS,
            "temperature": 0.1
        }
        try:
            async with httpx.AsyncClient(timeout=settings.SLM_TIMEOUT_SECONDS) as client:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code != 200:
                    raise ModelHealthCheckError(f"OpenAI endpoint returned HTTP {res.status_code}: {res.text}")
                data = res.json()
                return data["choices"][0]["message"]["content"]
        except httpx.TimeoutException:
            raise SLMLatencyExceededError(f"OpenAI provider generation timed out after {settings.SLM_TIMEOUT_SECONDS}s")
        except Exception as e:
            raise ModelHealthCheckError(f"Failed to communicate with OpenAI-compatible endpoint: {e}")

def get_slm_provider() -> BaseSLMProvider:
    if settings.SLM_PROVIDER == "ollama":
        return OllamaSLMProvider()
    elif settings.SLM_PROVIDER == "openai":
        return OpenAISLMProvider()
    else:
        return MockSLMProvider()
