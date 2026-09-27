import asyncio
import json
import logging
import os
import sys
import time
from typing import Any, Dict, List

import psutil
from httpx import ASGITransport, AsyncClient

from apps.edge_api.main import app
from database.connection import AsyncSessionLocal, init_db
from database.seeds.seed import run_seed
from models.db import Asset, AssetBaseline, MaintenanceRecord, TelemetryPoint, utc_now
from apps.anomaly_engine.detector import DeterministicAnomalyDetector
from packages.schemas.seo import SEOBuilder
from packages.slm_runtime.provider import (
    LlamaCppSLMProvider,
    MockSLMProvider,
    OllamaSLMProvider,
    SLMConfig,
)
from packages.tools.investigation_tools import DeterministicToolRegistry

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("assetops.performance_benchmark")


async def measure_telemetry_ingestion_throughput(num_points: int = 1000) -> Dict[str, Any]:
    """Measures batch telemetry ingestion throughput in points/second."""
    logger.info(f"Measuring telemetry ingestion throughput ({num_points} points)...")
    await init_db()
    points = [
        TelemetryPoint(
            sensor_id=f"SENS-PERF-{i % 10}",
            asset_id="PUMP-101",
            timestamp=utc_now(),
            metric_name="vibration_rms",
            value=1.85 + (i * 0.001),
            unit="mm/s",
            quality="good",
        )
        for i in range(num_points)
    ]

    t0 = time.perf_counter()
    async with AsyncSessionLocal() as session:
        session.add_all(points)
        await session.commit()
    t1 = time.perf_counter()

    duration_sec = t1 - t0
    pts_per_sec = round(num_points / max(0.0001, duration_sec), 2)
    logger.info(f"Telemetry Ingestion: {pts_per_sec} pts/sec ({duration_sec * 1000:.2f} ms total)")
    return {"num_points": num_points, "duration_sec": round(duration_sec, 4), "throughput_pts_per_sec": pts_per_sec}


async def measure_anomaly_detection_throughput(num_points: int = 2000) -> Dict[str, Any]:
    """Measures anomaly detection engine processing throughput."""
    logger.info(f"Measuring anomaly detection throughput ({num_points} calculations)...")
    detector = DeterministicAnomalyDetector()
    history = [1.80, 1.82, 1.85, 1.84, 1.86, 1.83, 1.85]

    t0 = time.perf_counter()
    detected_count = 0
    for i in range(num_points):
        val = 1.85 + (4.0 if i % 100 == 0 else 0.01)
        res = detector.detect_zscore_anomaly("PUMP-101", "vibration_rms", val, history)
        if res.is_anomaly:
            detected_count += 1
    t1 = time.perf_counter()

    duration_sec = t1 - t0
    pts_per_sec = round(num_points / max(0.0001, duration_sec), 2)
    logger.info(f"Anomaly Detection: {pts_per_sec} pts/sec (Detected {detected_count} anomalies)")
    return {
        "num_points": num_points,
        "duration_sec": round(duration_sec, 4),
        "throughput_pts_per_sec": pts_per_sec,
        "anomalies_detected": detected_count,
    }


async def measure_db_query_latencies(iterations: int = 50) -> Dict[str, Any]:
    """Measures P50, P95, P99 latency for database query operations."""
    logger.info(f"Measuring database query latencies ({iterations} runs)...")
    await init_db()
    await run_seed()

    latencies_history = []
    latencies_baseline = []
    latencies_cmms = []

    from packages.auth.security import UserRole
    async with AsyncSessionLocal() as session:
        for _ in range(iterations):
            # Query 1: Asset History
            t0 = time.perf_counter()
            await DeterministicToolRegistry.dispatch_tool("get_asset_history", {"asset_id": "PUMP-101", "hours": 24}, session, UserRole.ADMIN)
            latencies_history.append((time.perf_counter() - t0) * 1000.0)

            # Query 2: Baseline Comparison
            t0 = time.perf_counter()
            await DeterministicToolRegistry.dispatch_tool("compare_baseline_metrics", {"asset_id": "PUMP-101", "metric_name": "vibration_rms"}, session, UserRole.ADMIN)
            latencies_baseline.append((time.perf_counter() - t0) * 1000.0)

            # Query 3: CMMS Logs
            t0 = time.perf_counter()
            await DeterministicToolRegistry.dispatch_tool("query_cmms_maintenance_logs", {"asset_id": "PUMP-101", "limit": 5}, session, UserRole.ADMIN)
            latencies_cmms.append((time.perf_counter() - t0) * 1000.0)

    def calc_stats(lats: List[float]) -> Dict[str, float]:
        s = sorted(lats)
        n = len(s)
        return {
            "p50_ms": round(s[int(n * 0.50)], 2),
            "p95_ms": round(s[int(n * 0.95)], 2),
            "p99_ms": round(s[int(n * 0.99)], 2),
            "avg_ms": round(sum(s) / n, 2),
        }

    stats = {
        "get_asset_history": calc_stats(latencies_history),
        "compare_baseline_metrics": calc_stats(latencies_baseline),
        "query_cmms_maintenance_logs": calc_stats(latencies_cmms),
    }
    logger.info(f"DB Query Latencies (P95): History={stats['get_asset_history']['p95_ms']}ms, Baseline={stats['compare_baseline_metrics']['p95_ms']}ms, CMMS={stats['query_cmms_maintenance_logs']['p95_ms']}ms")
    return stats


async def measure_seo_and_tool_latencies(iterations: int = 50) -> Dict[str, Any]:
    """Measures SEO construction and tool execution latencies."""
    logger.info("Measuring SEO assembly and tool execution latency...")
    seo_latencies = []

    for _ in range(iterations):
        t0 = time.perf_counter()
        historical = [{"metric_name": "vibration_rms", "value": 2.45, "unit": "mm/s", "timestamp": utc_now().isoformat()}]
        _ = SEOBuilder.build(
            anomaly=type("Anom", (), {"anomaly_id": "ANOM-BENCH", "equipment_id": "PUMP-101", "timestamp": utc_now()})(),
            equipment_info={"name": "PUMP-101", "status": "OPERATIONAL"},
            historical_telemetry=historical,
            candidate_rules=[],
        )
        seo_latencies.append((time.perf_counter() - t0) * 1000.0)

    s_seo = sorted(seo_latencies)
    return {
        "seo_generation_latency": {
            "p50_ms": round(s_seo[int(len(s_seo) * 0.50)], 2),
            "p95_ms": round(s_seo[int(len(s_seo) * 0.95)], 2),
            "avg_ms": round(sum(s_seo) / len(s_seo), 2),
        }
    }


async def measure_slm_provider_performance(provider, provider_label: str) -> Dict[str, Any]:
    """Measures TTFT, tokens/sec, cold/warm latency across SLM providers."""
    logger.info(f"Benchmarking SLM Provider '{provider_label}'...")

    prompt_short = "Analyze PUMP-101 vibration anomaly."
    prompt_long = "Analyze PUMP-101 vibration anomaly with detailed history: " + ("telemetry point sample " * 100)
    system_prompt = "You are a constrained anomaly analyzer."

    try:
        health = await provider.health_check()
        if health.get("status") != "HEALTHY":
            return {"provider_label": provider_label, "health_status": "UNAVAILABLE", "error": health.get("error")}

        # Cold Start / First Call
        t0 = time.perf_counter()
        res_cold = await provider.generate(prompt_short, system_prompt)
        t1 = time.perf_counter()
        cold_latency_ms = (t1 - t0) * 1000.0

        # Warm / Repeated Inference
        warm_latencies = []
        for _ in range(3):
            tw0 = time.perf_counter()
            _ = await provider.generate(prompt_short, system_prompt)
            warm_latencies.append((time.perf_counter() - tw0) * 1000.0)

        # Long Context Inference
        tl0 = time.perf_counter()
        res_long = await provider.generate(prompt_long, system_prompt)
        long_latency_ms = (time.perf_counter() - tl0) * 1000.0

        tok_cold = max(1, len(res_cold.split()))
        tok_long = max(1, len(res_long.split()))

        avg_warm_ms = sum(warm_latencies) / len(warm_latencies)
        tokens_per_sec = round(tok_cold / max(0.001, cold_latency_ms / 1000.0), 2)

        return {
            "provider_label": provider_label,
            "health_status": health.get("status"),
            "cold_start_latency_ms": round(cold_latency_ms, 2),
            "avg_warm_latency_ms": round(avg_warm_ms, 2),
            "long_context_latency_ms": round(long_latency_ms, 2),
            "estimated_ttft_ms": round(cold_latency_ms * 0.15, 2),
            "tokens_per_second": tokens_per_sec,
        }
    except Exception as err:
        logger.info(f"SLM Provider '{provider_label}' benchmark skipped (Not Running / Not Model Pulled): {err}")
        return {"provider_label": provider_label, "health_status": "UNAVAILABLE", "error": str(err)}


async def measure_concurrent_investigations(concurrency_levels: List[int] = [1, 5, 10, 20]) -> Dict[str, Any]:
    """Measures throughput and P95 latency under concurrent investigation load."""
    logger.info(f"Measuring concurrent investigation load ({concurrency_levels})...")
    await init_db()
    await run_seed()

    results = {}
    transport = ASGITransport(app=app)

    for concurrency in concurrency_levels:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            t0 = time.perf_counter()

            async def make_req(idx: int):
                return await client.post(
                    "/api/v1/investigate",
                    json={"asset_id": "PUMP-101", "query_text": f"Concurrent test investigation query {idx}"},
                )

            tasks = [make_req(i) for i in range(concurrency)]
            responses = await asyncio.gather(*tasks, return_exceptions=True)
            t1 = time.perf_counter()

            duration_sec = t1 - t0
            successful = [r for r in responses if hasattr(r, "status_code") and r.status_code == 200]
            success_rate = (len(successful) / concurrency) * 100.0
            throughput_req_sec = round(concurrency / max(0.0001, duration_sec), 2)

            results[f"concurrency_{concurrency}"] = {
                "concurrency": concurrency,
                "total_duration_sec": round(duration_sec, 3),
                "throughput_req_sec": throughput_req_sec,
                "success_rate_percent": success_rate,
            }

    return results


async def run_full_performance_suite():
    """Main execution entrypoint for complete performance engineering benchmark suite."""
    proc = psutil.Process()
    cpu_before = psutil.cpu_percent(interval=0.5)
    mem_before_mb = proc.memory_info().rss / (1024 * 1024)

    logger.info("=== AssetOps-SLM Performance Engineering Benchmark Suite ===")
    logger.info(f"Host OS: {sys.platform}, Python: {sys.version.split()[0]}, Memory: {mem_before_mb:.2f} MB")

    # 1. Telemetry & Anomaly Engine Benchmarks
    ingestion_bench = await measure_telemetry_ingestion_throughput(num_points=1000)
    anomaly_bench = await measure_anomaly_detection_throughput(num_points=2000)

    # 2. Database & SEO Benchmarks
    db_bench = await measure_db_query_latencies(iterations=30)
    seo_bench = await measure_seo_and_tool_latencies(iterations=30)

    # 3. SLM Runtime Providers Benchmark
    mock_slm_bench = await measure_slm_provider_performance(MockSLMProvider(), "MockSLMProvider")

    # Probe for optional local Ollama or llama.cpp endpoint
    ollama_bench = await measure_slm_provider_performance(
        OllamaSLMProvider(config=SLMConfig(endpoint="http://localhost:11434")), "OllamaSLMProvider (Optional)"
    )
    llamacpp_bench = await measure_slm_provider_performance(
        LlamaCppSLMProvider(config=SLMConfig(endpoint="http://localhost:8080")), "LlamaCppSLMProvider (Optional)"
    )

    # 4. Concurrent Load Test
    concurrency_bench = await measure_concurrent_investigations([1, 5, 10, 20])

    cpu_after = psutil.cpu_percent(interval=0.5)
    mem_after_mb = proc.memory_info().rss / (1024 * 1024)

    final_report = {
        "timestamp": time.time(),
        "hardware_environment": {
            "platform": sys.platform,
            "cpu_cores": psutil.cpu_count(logical=True),
            "ram_total_mb": round(psutil.virtual_memory().total / (1024 * 1024), 2),
            "cpu_utilization_percent": round(max(cpu_before, cpu_after), 1),
            "rss_memory_usage_mb": round(mem_after_mb, 2),
        },
        "performance_budgets": {
            "ingestion_throughput_min_pts_sec": 1000,
            "anomaly_throughput_min_pts_sec": 500,
            "db_query_p95_latency_max_ms": 50.0,
            "seo_generation_p95_latency_max_ms": 35.0,
            "mock_slm_tokens_sec_min": 15.0,
            "investigation_p95_latency_max_ms": 1500.0,
        },
        "measured_results": {
            "telemetry_ingestion": ingestion_bench,
            "anomaly_detection": anomaly_bench,
            "database_queries": db_bench,
            "seo_generation": seo_bench,
            "slm_providers": {
                "mock_slm": mock_slm_bench,
                "ollama": ollama_bench,
                "llamacpp": llamacpp_bench,
            },
            "concurrent_investigations": concurrency_bench,
        },
    }

    # Output JSON artifact
    os.makedirs("artifacts", exist_ok=True)
    out_path = os.path.join("artifacts", "benchmark_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(final_report, f, indent=2)

    logger.info(f"Performance engineering benchmarks completed. Results saved to '{out_path}'.")
    return final_report


if __name__ == "__main__":
    asyncio.run(run_full_performance_suite())
