import pytest

from packages.config import settings
from packages.slm_runtime.benchmark import SLMRuntimeBenchmarker
from packages.slm_runtime.provider import (
    LlamaCppSLMProvider,
    MockSLMProvider,
    OllamaSLMProvider,
    OpenAISLMProvider,
    SLMConfig,
)


@pytest.mark.asyncio
async def test_mock_slm_provider_health_check_and_generation():
    provider = MockSLMProvider()

    # Health check
    health = await provider.health_check()
    assert health["status"] == "HEALTHY"
    assert health["provider"] == "MockSLMProvider"

    # Generation triggers expected tool call
    res_tool = await provider.generate("Check telemetry for PUMP-101", "system prompt")
    assert "get_asset_history" in res_tool

    # Metrics recorded
    assert provider.metrics.total_requests == 1
    assert provider.metrics.successful_requests == 1


@pytest.mark.asyncio
async def test_slm_provider_model_swapping():
    # Test swapping between 270M and 1.5B class models via config
    config_270m = SLMConfig(model_name="smollm2:270m", model_version="1.0.0")
    provider_270m = MockSLMProvider(config=config_270m)
    assert provider_270m.config.model_name == "smollm2:270m"

    config_15b = SLMConfig(model_name="qwen2.5-coder:1.5b", model_version="1.5.0")
    provider_15b = MockSLMProvider(config=config_15b)
    assert provider_15b.config.model_name == "qwen2.5-coder:1.5b"


@pytest.mark.asyncio
async def test_llamacpp_adapter_interface():
    config = SLMConfig(endpoint="http://localhost:8080", model_name="llama-3.2-1b.gguf")
    provider = LlamaCppSLMProvider(config=config)
    assert provider.config.endpoint == "http://localhost:8080"
    assert provider.config.model_name == "llama-3.2-1b.gguf"


@pytest.mark.asyncio
async def test_ollama_and_openai_adapters_instantiation():
    ollama = OllamaSLMProvider()
    assert ollama.config.model_name == settings.SLM_MODEL_NAME

    openai = OpenAISLMProvider()
    assert openai.config.model_name == settings.SLM_MODEL_NAME


@pytest.mark.asyncio
async def test_slm_benchmark_machine_readable_output():
    benchmarker = SLMRuntimeBenchmarker()
    res = await benchmarker.run_benchmark()

    assert res.model_name == settings.SLM_MODEL_NAME
    assert res.tokens_per_second > 0
    assert res.total_latency_ms >= 0
    assert res.rss_memory_mb > 0
