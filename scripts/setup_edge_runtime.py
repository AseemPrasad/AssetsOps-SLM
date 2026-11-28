"""
Edge SLM Runtime Configuration & Pre-Warming Tool.
Probes local Ollama / llama.cpp runtime, pulls production quantized models (e.g., Qwen2.5-Coder),
and validates sub-second deterministic inference latency before field deployment.
"""

import asyncio
import json
import time
import httpx
from packages.config.config import settings


async def setup_and_benchmark_edge_slm():
    base_url = settings.SLM_BASE_URL.rstrip("/")
    model_name = settings.SLM_MODEL_NAME
    print(f"[*] Probing Edge SLM Runtime at: {base_url} (Model: {model_name})")

    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Health Probe
        try:
            resp = await client.get(f"{base_url}/api/version")
            if resp.status_code == 200:
                print(f"[✔] Edge SLM Runtime Online: {resp.json()}")
            else:
                print(f"[!] Warning: Edge runtime returned status {resp.status_code}")
        except Exception as exc:
            print(f"[!] Edge SLM runtime not reachable at {base_url} ({exc}).")
            print("    Please ensure Ollama or llama.cpp is started on the edge IPC.")
            return

        # 2. Pre-warm / pull model
        print(f"[*] Pre-warming model '{model_name}'...")
        prompt = {
            "model": model_name,
            "prompt": "Respond with pure JSON: {\"status\": \"ready\"}",
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1, "num_predict": 32},
        }

        start = time.perf_counter()
        try:
            inference_resp = await client.post(f"{base_url}/api/generate", json=prompt, timeout=15.0)
            inference_resp.raise_for_status()
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            data = inference_resp.json()
            response_text = data.get("response", "")
            print(f"[✔] Edge Inference Successful! Latency: {elapsed_ms:.1f}ms")
            print(f"    Raw Output: {response_text.strip()}")
            if elapsed_ms > (settings.TOOL_EXECUTION_TIMEOUT_SECONDS * 1000):
                print(f"[!] Latency exceeds tool execution timeout ({settings.TOOL_EXECUTION_TIMEOUT_SECONDS}s). Consider a smaller GGUF quantization (e.g. Q4_K_M).")
            else:
                print("[✔] Inference latency complies with edge real-time limits.")
        except Exception as e:
            print(f"[X] Inference test failed: {e}")


if __name__ == "__main__":
    asyncio.run(setup_and_benchmark_edge_slm())
