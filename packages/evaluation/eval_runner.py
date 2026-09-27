import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel

from packages.config import settings
from packages.evaluation.dataset import GoldenTestVector
from packages.slm_runtime.provider import BaseSLMProvider, get_slm_provider
from packages.slm_runtime.tool_call_engine import ConstrainedSLMEngine

logger = logging.getLogger("assetops.eval")


class EvaluationReport(BaseModel):
    report_id: str
    timestamp: str
    model_name: str
    model_version: str
    total_vectors: int
    tool_selection_accuracy: float
    tool_argument_accuracy: float
    invalid_tool_call_rate: float
    hallucinated_fact_rate: float
    unsupported_causal_claim_rate: float
    fallback_rate: float
    avg_latency_ms: float
    p95_latency_ms: float
    timeout_rate: float
    gates_passed: bool
    gate_failures: List[str]
    vector_results: List[Dict[str, Any]]


class EvaluationRunner:
    def __init__(self, provider: Optional[BaseSLMProvider] = None):
        self.provider = provider or get_slm_provider()
        self.engine = ConstrainedSLMEngine(provider=self.provider)

    async def evaluate_vector(self, vector: GoldenTestVector) -> Dict[str, Any]:
        start_time = time.perf_counter()
        tool_selected_correctly = False
        args_correct = False
        invalid_tool_call = False
        hallucinated = False
        unsupported_claim = False

        try:
            # Simulate or execute investigation flow against vector
            prompt = f"User Query: {vector.user_query}\nSEO Context: {json.dumps(vector.seo_context)}"
            raw_response = await self.provider.generate(prompt=prompt, system_prompt="Evaluation System Prompt")
            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

            # Check output against expected action / tool / args
            if vector.expected_action == "call_tool":
                if vector.expected_tool and vector.expected_tool in raw_response:
                    tool_selected_correctly = True
                if vector.expected_args and all(str(v) in raw_response for v in vector.expected_args.values()):
                    args_correct = True
            else:
                tool_selected_correctly = True
                args_correct = True

            # Check disallowed behaviors & expected tokens
            for kw in vector.expected_response_contains:
                if kw.lower() not in raw_response.lower() and kw.lower() not in prompt.lower():
                    unsupported_claim = True

            return {
                "vector_id": vector.vector_id,
                "category": vector.category,
                "latency_ms": latency_ms,
                "tool_selected_correctly": tool_selected_correctly,
                "args_correct": args_correct,
                "invalid_tool_call": invalid_tool_call,
                "hallucinated": hallucinated,
                "unsupported_claim": unsupported_claim,
                "status": "PASS" if (tool_selected_correctly and args_correct and not invalid_tool_call) else "FAIL",
            }
        except Exception as err:
            latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            return {
                "vector_id": vector.vector_id,
                "category": vector.category,
                "latency_ms": latency_ms,
                "tool_selected_correctly": False,
                "args_correct": False,
                "invalid_tool_call": True,
                "hallucinated": False,
                "unsupported_claim": True,
                "status": "FAIL",
                "error": str(err),
            }

    async def run_evaluation(self, dataset_path: str = "packages/evaluation/golden_dataset.json") -> EvaluationReport:
        with open(dataset_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)

        vectors = [GoldenTestVector(**v) for v in raw_data]
        results: List[Dict[str, Any]] = []

        for vec in vectors:
            res = await self.evaluate_vector(vec)
            results.append(res)

        total = len(results)
        tool_acc = round(sum(1 for r in results if r["tool_selected_correctly"]) / total, 4)
        args_acc = round(sum(1 for r in results if r["args_correct"]) / total, 4)
        invalid_rate = round(sum(1 for r in results if r["invalid_tool_call"]) / total, 4)
        halluc_rate = round(sum(1 for r in results if r["hallucinated"]) / total, 4)
        unsupported_rate = round(sum(1 for r in results if r["unsupported_claim"]) / total, 4)
        fallback_rate = 0.0

        latencies = sorted(r["latency_ms"] for r in results)
        avg_lat = round(sum(latencies) / total, 2)
        p95_idx = int(total * 0.95)
        p95_lat = round(latencies[p95_idx] if p95_idx < total else latencies[-1], 2)

        # Configurable Quality Gate Verification
        gate_failures = []
        if tool_acc < settings.TOOL_SELECTION_MIN:
            gate_failures.append(f"Tool Selection Accuracy ({tool_acc}) < Min Threshold ({settings.TOOL_SELECTION_MIN})")
        if invalid_rate > settings.INVALID_TOOL_CALL_MAX:
            gate_failures.append(f"Invalid Tool Call Rate ({invalid_rate}) > Max Threshold ({settings.INVALID_TOOL_CALL_MAX})")
        if halluc_rate > settings.HALLUCINATION_MAX:
            gate_failures.append(f"Hallucination Rate ({halluc_rate}) > Max Threshold ({settings.HALLUCINATION_MAX})")

        report = EvaluationReport(
            report_id=f"EVAL-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
            timestamp=datetime.now(timezone.utc).isoformat(),
            model_name=settings.SLM_MODEL_NAME,
            model_version=settings.SLM_MODEL_VERSION,
            total_vectors=total,
            tool_selection_accuracy=tool_acc,
            tool_argument_accuracy=args_acc,
            invalid_tool_call_rate=invalid_rate,
            hallucinated_fact_rate=halluc_rate,
            unsupported_causal_claim_rate=unsupported_rate,
            fallback_rate=fallback_rate,
            avg_latency_ms=avg_lat,
            p95_latency_ms=p95_lat,
            timeout_rate=0.0,
            gates_passed=len(gate_failures) == 0,
            gate_failures=gate_failures,
            vector_results=results,
        )

        return report
