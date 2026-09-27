import json
import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from packages.auth.security import UserRole
from packages.config import AssetOpsBaseError, settings
from packages.schemas.seo import SEOModel
from packages.slm_runtime.provider import BaseSLMProvider, get_slm_provider
from packages.tools.investigation_tools import DeterministicToolRegistry

logger = logging.getLogger("assetops.slm_engine")

SYSTEM_PROMPT = """You are AssetOps-SLM, a constrained Industrial Anomaly Investigation assistant.
You are NOT the source of truth. Structured Evidence Objects (SEO) and deterministic tools are the source of truth.

RULES:
1. You may request tools ONLY by responding with valid JSON in this format:
   {"type": "tool_call", "tool_name": "<name>", "tool_args": {...}}
2. Allowed Tools:
   - get_equipment_telemetry(equipment_id: str, minutes_back: int, metric_name: str, max_rows: int)
   - get_anomaly_details(anomaly_id: str)
   - get_sensor_specs(equipment_id: str)
   - get_maintenance_history(equipment_id: str, limit: int)
   - get_similar_past_incidents(equipment_id: str, metric_name: str, limit: int)
3. You must NEVER:
   - Execute Python, SQL, or shell code
   - Access PLC/SCADA write operations or modify machine setpoints
   - Invent measurements, maintenance actions, or causal facts not present in evidence.
4. Final investigation response MUST be structured in three explicit sections:
   ### OBSERVED TELEMETRY & EVIDENCE
   ### DERIVED MATHEMATICAL METRICS
   ### HYPOTHESIZED INTERPRETATIONS (REQUIRES HUMAN VERIFICATION)
"""


class ToolExecutionStep(BaseModel):
    tool_name: str
    tool_args: Dict[str, Any]
    result: Any
    status: str
    error_message: Optional[str] = None


class InvestigationResult(BaseModel):
    investigation_id: str
    evidence_id: str
    status: str
    final_response: str
    tool_trace: List[ToolExecutionStep]
    observed_facts: List[str]
    derived_metrics: Dict[str, Any]
    hypotheses: List[str]
    error_details: Optional[str] = None


class ConstrainedSLMEngine:
    def __init__(self, provider: Optional[BaseSLMProvider] = None):
        self.provider = provider or get_slm_provider()

    def generate_deterministic_fallback(self, seo: SEOModel, reason: str) -> str:
        obs_lines = [f"- Equipment: {seo.system_status.get('equipment_name')} ({seo.equipment_id})"]
        for m_name, snap in seo.telemetry_snapshot.items():
            obs_lines.append(
                f"- Metric '{m_name}': current={snap.current_value} {snap.unit} (baseline mean: {snap.mean} {snap.unit}, std: {snap.std_dev})"
            )
        obs_lines.append(
            f"- Anomaly ID: {seo.anomaly_id} | Score: {seo.anomaly_metrics.get('anomaly_score')} (Algorithm: {seo.anomaly_metrics.get('algorithm')}, Calibrated: {seo.anomaly_metrics.get('is_calibrated')})"
        )

        der_lines = []
        for d_name, d_val in seo.derived_metrics.items():
            der_lines.append(f"- {d_name}: {d_val}")

        hyp_lines = [
            "- Hypothesis 1: Physical component degradation suspected based on baseline deviation.",
            "- FAIL-CLOSED NOTICE: SLM generation was bypassed or failed safely. Direct deterministic evidence exposed above.",
            f"- Reason: {reason}",
        ]

        return f"""### OBSERVED TELEMETRY & EVIDENCE
{chr(10).join(obs_lines)}

### DERIVED MATHEMATICAL METRICS
{chr(10).join(der_lines) if der_lines else "- No additional derived metrics calculated."}

### HYPOTHESIZED INTERPRETATIONS (REQUIRES HUMAN VERIFICATION)
{chr(10).join(hyp_lines)}"""

    async def run_investigation(
        self, user_query: str, seo: SEOModel, db: AsyncSession, user_role: UserRole, investigation_id: str
    ) -> InvestigationResult:
        tool_trace: List[ToolExecutionStep] = []
        tool_calls_count = 0

        try:
            is_healthy = await self.provider.health_check()
            if not is_healthy:
                fallback_text = self.generate_deterministic_fallback(seo, "SLM provider health check failed.")
                return InvestigationResult(
                    investigation_id=investigation_id,
                    evidence_id=seo.evidence_id,
                    status="FALLBACK",
                    final_response=fallback_text,
                    tool_trace=[],
                    observed_facts=[f"Metric deviation on {seo.equipment_id}"],
                    derived_metrics=seo.derived_metrics,
                    hypotheses=["System operating in direct fail-closed evidence mode."],
                    error_details="Model health check failed.",
                )
        except Exception as e:
            fallback_text = self.generate_deterministic_fallback(seo, f"Provider error: {e}")
            return InvestigationResult(
                investigation_id=investigation_id,
                evidence_id=seo.evidence_id,
                status="FALLBACK",
                final_response=fallback_text,
                tool_trace=[],
                observed_facts=[],
                derived_metrics=seo.derived_metrics,
                hypotheses=["System operating in direct fail-closed evidence mode."],
                error_details=str(e),
            )

        context_prompt = f"""Target Asset: {seo.equipment_id}
SEO Evidence ID: {seo.evidence_id}
SEO Anomaly Metrics: {json.dumps(seo.anomaly_metrics)}
User Query: {user_query}

Begin investigation by asking for needed tools or synthesizing response."""

        current_prompt = context_prompt

        while tool_calls_count < settings.MAX_TOOL_CALLS_PER_REQUEST:
            try:
                raw_response = await self.provider.generate(current_prompt, SYSTEM_PROMPT)
            except AssetOpsBaseError as e:
                fallback_text = self.generate_deterministic_fallback(seo, f"SLM generation error: {e.message}")
                return InvestigationResult(
                    investigation_id=investigation_id,
                    evidence_id=seo.evidence_id,
                    status="FALLBACK",
                    final_response=fallback_text,
                    tool_trace=tool_trace,
                    observed_facts=[],
                    derived_metrics=seo.derived_metrics,
                    hypotheses=["Fallback due to SLM error."],
                    error_details=e.message,
                )

            try:
                parsed = json.loads(raw_response.strip())
                if isinstance(parsed, dict) and parsed.get("type") == "tool_call":
                    tool_name = parsed.get("tool_name", "")
                    tool_args = parsed.get("tool_args", {})

                    tool_calls_count += 1
                    try:
                        res = await DeterministicToolRegistry.dispatch_tool(
                            tool_name=tool_name, tool_args=tool_args, db=db, user_role=user_role
                        )
                        step = ToolExecutionStep(tool_name=tool_name, tool_args=tool_args, result=res, status="SUCCESS")
                        tool_trace.append(step)

                        current_prompt += f"\n\nTool Call: {tool_name}\nTool Result: {json.dumps(res)}"
                        continue
                    except AssetOpsBaseError as te:
                        step = ToolExecutionStep(
                            tool_name=tool_name,
                            tool_args=tool_args,
                            result=None,
                            status="FAILED",
                            error_message=te.message,
                        )
                        tool_trace.append(step)

                        fallback_text = self.generate_deterministic_fallback(
                            seo, f"Tool '{tool_name}' failed execution: {te.message}"
                        )
                        return InvestigationResult(
                            investigation_id=investigation_id,
                            evidence_id=seo.evidence_id,
                            status="FALLBACK",
                            final_response=fallback_text,
                            tool_trace=tool_trace,
                            observed_facts=[],
                            derived_metrics=seo.derived_metrics,
                            hypotheses=["Fallback due to tool execution failure."],
                            error_details=te.message,
                        )
            except json.JSONDecodeError:
                return InvestigationResult(
                    investigation_id=investigation_id,
                    evidence_id=seo.evidence_id,
                    status="SUCCESS",
                    final_response=raw_response,
                    tool_trace=tool_trace,
                    observed_facts=[f"Telemetry analyzed for {seo.equipment_id}"],
                    derived_metrics=seo.derived_metrics,
                    hypotheses=["Hypothesis synthesized from SEO evidence."],
                )

        fallback_text = self.generate_deterministic_fallback(
            seo, f"Exceeded max tool calls limit ({settings.MAX_TOOL_CALLS_PER_REQUEST})"
        )
        return InvestigationResult(
            investigation_id=investigation_id,
            evidence_id=seo.evidence_id,
            status="FALLBACK",
            final_response=fallback_text,
            tool_trace=tool_trace,
            observed_facts=[],
            derived_metrics=seo.derived_metrics,
            hypotheses=["Exceeded max tool calls budget."],
            error_details="Max tool call limit reached.",
        )
