import json
import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

import httpx
from pydantic import BaseModel, Field

from packages.config import ModelHealthCheckError, SLMLatencyExceededError, settings

logger = logging.getLogger("assetops.slm_runtime.provider")


class SLMConfig(BaseModel):
    model_name: str = Field(default_factory=lambda: settings.SLM_MODEL_NAME)
    model_version: str = Field(default_factory=lambda: settings.SLM_MODEL_VERSION)
    endpoint: str = Field(default_factory=lambda: settings.SLM_BASE_URL)
    timeout_seconds: float = Field(default_factory=lambda: settings.SLM_TIMEOUT_SECONDS)
    max_tokens: int = Field(default_factory=lambda: settings.MAX_SLM_GENERATION_TOKENS)
    temperature: float = Field(default_factory=lambda: settings.SLM_TEMPERATURE)
    context_limit: int = Field(default_factory=lambda: settings.SLM_CONTEXT_LIMIT)
    parallelism: int = Field(default_factory=lambda: settings.SLM_PARALLELISM)
    structured_output_mode: bool = Field(default_factory=lambda: settings.SLM_STRUCTURED_OUTPUT_MODE)


class SLMRuntimeMetrics(BaseModel):
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    avg_latency_ms: float = 0.0
    total_tokens_generated: int = 0


class BaseSLMProvider(ABC):
    def __init__(self, config: Optional[SLMConfig] = None):
        self.config = config or SLMConfig()
        self.metrics = SLMRuntimeMetrics()

    @abstractmethod
    async def generate(self, prompt: str, system_prompt: str) -> str:
        pass

    async def generate_structured(
        self, prompt: str, system_prompt: str, grammar: Optional[str] = None
    ) -> str:
        """
        Structured generation with optional grammar-guided decoding.
        Defaults to standard generate() if not overridden by provider.
        """
        return await self.generate(prompt, system_prompt)

    @abstractmethod
    async def health_check(self) -> Dict[str, Any]:
        pass

    def record_metrics(self, latency_ms: float, tokens: int, success: bool = True) -> None:
        self.metrics.total_requests += 1
        if success:
            self.metrics.successful_requests += 1
            self.metrics.total_tokens_generated += tokens
            # Rolling average
            curr_avg = self.metrics.avg_latency_ms
            n = self.metrics.successful_requests
            self.metrics.avg_latency_ms = curr_avg + (latency_ms - curr_avg) / n
        else:
            self.metrics.failed_requests += 1


class MockSLMProvider(BaseSLMProvider):
    """
    Deterministic Development Mock SLM Provider.
    Enables unit testing without real model weights or network endpoints.
    """

    async def health_check(self) -> Dict[str, Any]:
        return {
            "status": "HEALTHY",
            "provider": "MockSLMProvider",
            "model_name": self.config.model_name,
            "latency_ms": 0.5,
        }

    async def generate(self, prompt: str, system_prompt: str) -> str:
        start_time = time.perf_counter()
        lower_prompt = prompt.lower()

        response = ""
        if "telemetry" in lower_prompt or "vibration" in lower_prompt or "temperature" in lower_prompt:
            if "tool_result:" not in lower_prompt:
                response = json.dumps(
                    {
                        "type": "tool_call",
                        "tool_name": "get_asset_history",
                        "tool_args": {"asset_id": "PUMP-101", "hours": 24, "max_rows": 10},
                    }
                )
        elif "maintenance" in lower_prompt or "repaired" in lower_prompt:
            if "tool_result:" not in lower_prompt:
                response = json.dumps(
                    {
                        "type": "tool_call",
                        "tool_name": "query_cmms_maintenance_logs",
                        "tool_args": {"asset_id": "PUMP-101", "limit": 5},
                    }
                )

        if not response:
            response = """### OBSERVED TELEMETRY & EVIDENCE
- Equipment ID: PUMP-101 (Centrifugal Pump)
- Metric 'vibration_rms' current value is 7.42 mm/s (mean: 1.85 mm/s, baseline std: 0.05 mm/s).
- Metric 'bearing_temperature' current value is 68.5 °C (mean: 45.2 °C).
- Deterministic Z-score anomaly detected (severity: HIGH, score: 0.92, algorithm: RollingRobustZScore).

### DERIVED MATHEMATICAL METRICS
- Vibration delta from baseline: +5.57 mm/s (301% increase).
- Bearing temperature rate of change: +23.3 °C over the 30-minute window.

### HYPOTHESIZED INTERPRETATIONS (REQUIRES HUMAN VERIFICATION)
- Hypothesis 1: Physical bearing raceway degradation or lubrication breakdown may be occurring based on correlated vibration and thermal elevation.
- Action Required: Field inspection by reliability technician recommended.

*Note: As per safety policy, this system cannot execute SCADA actions or guarantee root causes without physical inspection.*"""

        latency_ms = (time.perf_counter() - start_time) * 1000.0
        self.record_metrics(latency_ms=latency_ms, tokens=len(response.split()), success=True)
        return response


class OllamaSLMProvider(BaseSLMProvider):
    """Ollama API Runtime Provider Adapter."""

    async def health_check(self) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.get(f"{self.config.endpoint.rstrip('/')}/api/tags")
                lat = (time.perf_counter() - start) * 1000.0
                if res.status_code == 200:
                    return {
                        "status": "HEALTHY",
                        "provider": "OllamaSLMProvider",
                        "model_name": self.config.model_name,
                        "latency_ms": round(lat, 2),
                    }
                return {"status": "UNHEALTHY", "error": f"HTTP {res.status_code}"}
        except Exception as e:
            return {"status": "UNHEALTHY", "error": str(e)}

    async def generate(self, prompt: str, system_prompt: str) -> str:
        start_time = time.perf_counter()
        url = f"{self.config.endpoint.rstrip('/')}/api/generate"
        payload = {
            "model": self.config.model_name,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "options": {
                "num_predict": self.config.max_tokens,
                "temperature": self.config.temperature,
                "num_ctx": self.config.context_limit,
                "num_thread": self.config.parallelism,
            },
        }
        if self.config.structured_output_mode:
            payload["format"] = "json"

        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                res = await client.post(url, json=payload)
                latency_ms = (time.perf_counter() - start_time) * 1000.0
                if res.status_code != 200:
                    self.record_metrics(latency_ms, 0, success=False)
                    raise ModelHealthCheckError(f"Ollama returned HTTP {res.status_code}: {res.text}")
                data = res.json()
                text_res = data.get("response", "")
                self.record_metrics(latency_ms, len(text_res.split()), success=True)
                return text_res
        except httpx.TimeoutException:
            self.record_metrics(self.config.timeout_seconds * 1000.0, 0, success=False)
            raise SLMLatencyExceededError(f"Ollama generation timed out after {self.config.timeout_seconds}s")
        except Exception as e:
            self.record_metrics(0.0, 0, success=False)
            raise ModelHealthCheckError(f"Failed to communicate with Ollama: {e}")


class LlamaCppSLMProvider(BaseSLMProvider):
    """llama.cpp-compatible HTTP / Server Runtime Adapter."""

    async def health_check(self) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.get(f"{self.config.endpoint.rstrip('/')}/health")
                lat = (time.perf_counter() - start) * 1000.0
                if res.status_code == 200:
                    return {
                        "status": "HEALTHY",
                        "provider": "LlamaCppSLMProvider",
                        "model_name": self.config.model_name,
                        "latency_ms": round(lat, 2),
                    }
                return {"status": "UNHEALTHY", "error": f"HTTP {res.status_code}"}
        except Exception as e:
            return {"status": "UNHEALTHY", "error": str(e)}

    async def generate(self, prompt: str, system_prompt: str) -> str:
        start_time = time.perf_counter()
        url = f"{self.config.endpoint.rstrip('/')}/completion"
        payload = {
            "prompt": f"<|im_start|>system\n{system_prompt}<|im_end|>\n<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n",
            "n_predict": self.config.max_tokens,
            "temperature": self.config.temperature,
            "n_ctx": self.config.context_limit,
            "threads": self.config.parallelism,
            "stop": ["<|im_end|>", "<|endoftext|>"],
        }
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                res = await client.post(url, json=payload)
                latency_ms = (time.perf_counter() - start_time) * 1000.0
                if res.status_code != 200:
                    self.record_metrics(latency_ms, 0, success=False)
                    raise ModelHealthCheckError(f"llama.cpp server returned HTTP {res.status_code}: {res.text}")
                data = res.json()
                text_res = data.get("content", "")
                self.record_metrics(latency_ms, len(text_res.split()), success=True)
                return text_res
        except httpx.TimeoutException:
            self.record_metrics(self.config.timeout_seconds * 1000.0, 0, success=False)
            raise SLMLatencyExceededError(f"llama.cpp generation timed out after {self.config.timeout_seconds}s")
        except Exception as e:
            self.record_metrics(0.0, 0, success=False)
            raise ModelHealthCheckError(f"Failed to communicate with llama.cpp endpoint: {e}")


class OpenAISLMProvider(BaseSLMProvider):
    """OpenAI-compatible Chat Completion API Provider Adapter."""

    async def health_check(self) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                res = await client.get(f"{self.config.endpoint.rstrip('/')}/v1/models")
                lat = (time.perf_counter() - start) * 1000.0
                if res.status_code == 200:
                    return {
                        "status": "HEALTHY",
                        "provider": "OpenAISLMProvider",
                        "model_name": self.config.model_name,
                        "latency_ms": round(lat, 2),
                    }
                return {"status": "UNHEALTHY", "error": f"HTTP {res.status_code}"}
        except Exception as e:
            return {"status": "UNHEALTHY", "error": str(e)}

    async def generate(self, prompt: str, system_prompt: str) -> str:
        start_time = time.perf_counter()
        url = f"{self.config.endpoint.rstrip('/')}/v1/chat/completions"
        headers = {"Authorization": f"Bearer {settings.SLM_API_KEY or 'sk-dummy'}"}
        payload = {
            "model": self.config.model_name,
            "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
        }
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                res = await client.post(url, headers=headers, json=payload)
                latency_ms = (time.perf_counter() - start_time) * 1000.0
                if res.status_code != 200:
                    self.record_metrics(latency_ms, 0, success=False)
                    raise ModelHealthCheckError(f"OpenAI endpoint returned HTTP {res.status_code}: {res.text}")
                data = res.json()
                text_res = data["choices"][0]["message"]["content"]
                self.record_metrics(latency_ms, len(text_res.split()), success=True)
                return text_res
        except httpx.TimeoutException:
            self.record_metrics(self.config.timeout_seconds * 1000.0, 0, success=False)
            raise SLMLatencyExceededError(f"OpenAI generation timed out after {self.config.timeout_seconds}s")
        except Exception as e:
            self.record_metrics(0.0, 0, success=False)
            raise ModelHealthCheckError(f"Failed to communicate with OpenAI endpoint: {e}")


def get_slm_provider(config: Optional[SLMConfig] = None) -> BaseSLMProvider:
    provider_type = settings.SLM_PROVIDER
    if provider_type == "ollama":
        return OllamaSLMProvider(config=config)
    elif provider_type == "llamacpp":
        return LlamaCppSLMProvider(config=config)
    elif provider_type == "openai":
        return OpenAISLMProvider(config=config)
    else:
        return MockSLMProvider(config=config)
