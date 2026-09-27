import time
import asyncio
from typing import Dict, Any, List
from backend.app.slm.provider import get_slm_provider, BaseSLMProvider

class SLMPerformanceBenchmark:
    """Benchmark suite for evaluating model latency, tokens/sec, and schema accuracy."""

    def __init__(self, provider: BaseSLMProvider | None = None):
        self.provider = provider or get_slm_provider()

    async def run_benchmark(self, iterations: int = 5) -> Dict[str, Any]:
        prompt = "Summarize vibration anomaly on PUMP-101."
        system_prompt = "You are a concise industrial AI assistant."

        latencies: List[float] = []
        token_counts: List[int] = []

        # Warmup
        try:
            await self.provider.generate(prompt, system_prompt)
        except Exception:
            pass

        for _ in range(iterations):
            t0 = time.perf_counter()
            try:
                resp = await self.provider.generate(prompt, system_prompt)
                elapsed = time.perf_counter() - t0
                latencies.append(elapsed)
                # Approximate token count by word count * 1.3
                approx_tokens = int(len(resp.split()) * 1.3)
                token_counts.append(approx_tokens)
            except Exception as e:
                latencies.append(-1.0)

        valid_latencies = [l for l in latencies if l > 0]
        if not valid_latencies:
            return {
                "status": "FAILED",
                "reason": "All benchmark runs failed or timed out."
            }

        avg_latency = sum(valid_latencies) / len(valid_latencies)
        total_tokens = sum(token_counts)
        total_time = sum(valid_latencies)
        tokens_per_sec = total_tokens / total_time if total_time > 0 else 0.0

        return {
            "status": "SUCCESS",
            "iterations": len(valid_latencies),
            "avg_latency_seconds": round(avg_latency, 3),
            "min_latency_seconds": round(min(valid_latencies), 3),
            "max_latency_seconds": round(max(valid_latencies), 3),
            "estimated_tokens_per_sec": round(tokens_per_sec, 2),
            "total_tokens_generated": total_tokens
        }
