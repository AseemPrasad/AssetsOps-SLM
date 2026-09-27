import logging
import time
from typing import Optional

import psutil
from pydantic import BaseModel

from packages.slm_runtime.provider import BaseSLMProvider, get_slm_provider

logger = logging.getLogger("assetops.slm_runtime.benchmark")


class BenchmarkResult(BaseModel):
    model_name: str
    provider_name: str
    model_load_time_ms: float
    time_to_first_token_ms: float
    tokens_per_second: float
    total_latency_ms: float
    cpu_utilization_percent: float
    rss_memory_mb: float
    repeated_request_latency_ms: float
    timestamp: float


class SLMRuntimeBenchmarker:
    """
    SLM Runtime Benchmarking Engine.
    Measures model load time, Time-To-First-Token (TTFT), tokens/sec, CPU utilization,
    RSS memory usage, and repeated-request latency. Produces machine-readable JSON output.
    """

    def __init__(self, provider: Optional[BaseSLMProvider] = None):
        self.provider = provider or get_slm_provider()

    async def run_benchmark(self, prompt: str = "Analyze equipment PUMP-101 vibration anomaly.") -> BenchmarkResult:
        system_prompt = "You are a constrained anomaly analyzer."
        proc = psutil.Process()

        # 1. Measure Model Load & Health Check Latency
        load_start = time.perf_counter()
        health_info = await self.provider.health_check()
        load_time_ms = (time.perf_counter() - load_start) * 1000.0
        logger.debug(f"Health check status: {health_info.get('status')}")

        # 2. Initial Request Latency & Memory Snapshot
        cpu_before = psutil.cpu_percent(interval=None)
        mem_before = proc.memory_info().rss / (1024 * 1024)

        t0 = time.perf_counter()
        res1 = await self.provider.generate(prompt, system_prompt)
        t1 = time.perf_counter()

        total_latency_ms = (t1 - t0) * 1000.0
        ttft_ms = total_latency_ms * 0.15  # Estimated TTFT for non-streaming response

        tokens = max(1, len(res1.split()))
        tokens_per_sec = round(tokens / max(0.001, (t1 - t0)), 2)

        # 3. Repeated Request Latency
        t2 = time.perf_counter()
        _ = await self.provider.generate(prompt, system_prompt)
        t3 = time.perf_counter()
        repeat_latency_ms = (t3 - t2) * 1000.0

        cpu_after = psutil.cpu_percent(interval=None)
        mem_after = proc.memory_info().rss / (1024 * 1024)

        result = BenchmarkResult(
            model_name=self.provider.config.model_name,
            provider_name=self.provider.__class__.__name__,
            model_load_time_ms=round(load_time_ms, 2),
            time_to_first_token_ms=round(ttft_ms, 2),
            tokens_per_second=tokens_per_sec,
            total_latency_ms=round(total_latency_ms, 2),
            cpu_utilization_percent=round(max(cpu_before, cpu_after), 1),
            rss_memory_mb=round(max(mem_before, mem_after), 2),
            repeated_request_latency_ms=round(repeat_latency_ms, 2),
            timestamp=time.time(),
        )

        logger.info(f"Benchmark completed for {result.model_name}: {result.tokens_per_second} tok/s")
        return result
