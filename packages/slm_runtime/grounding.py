import re
from typing import Any, Dict, List, Set, Tuple
from pydantic import BaseModel, Field

from packages.schemas.seo import SEOModel


class GroundingReport(BaseModel):
    is_grounded: bool
    verified_numbers: List[float] = Field(default_factory=list)
    unverified_numbers: List[float] = Field(default_factory=list)
    grounding_ratio: float = 1.0
    notes: List[str] = Field(default_factory=list)


class NumericalGroundingVerifier:
    """
    Mathematical and Epistemic Grounding Verifier for SLM Responses.
    Extracts numerical claims from the generated text and cross-references them
    against the SEO (Structured Evidence Object) telemetry snapshots and tool execution results.
    """

    @staticmethod
    def extract_numbers_from_text(text: str) -> List[float]:
        # Matches integers and floats like 12, 12.34, -5.6, excluding markdown hashes or dates
        pattern = r"(?<![#\w])-?\b\d+(?:\.\d+)?\b"
        matches = re.findall(pattern, text)
        numbers = []
        for m in matches:
            try:
                val = float(m)
                # Ignore trivial small integers like 1, 2, 3 if they represent list numbering
                numbers.append(val)
            except ValueError:
                continue
        return numbers

    @classmethod
    def collect_evidence_numbers(
        cls, seo: Optional[SEOModel], tool_results: List[Dict[str, Any]]
    ) -> Set[float]:
        valid_nums: Set[float] = set()

        if seo:
            # Collect from telemetry snapshot
            for metric_snap in seo.telemetry_snapshot.values():
                for val in (metric_snap.current_value, metric_snap.mean, metric_snap.std_dev, metric_snap.min_val, metric_snap.max_val):
                    if val is not None:
                        valid_nums.add(round(float(val), 2))
                        valid_nums.add(round(float(val), 1))
                        valid_nums.add(round(float(val), 0))

            # Collect from derived metrics
            for val in seo.derived_metrics.values():
                if isinstance(val, (int, float)):
                    valid_nums.add(round(float(val), 2))
                    valid_nums.add(round(float(val), 1))

            # Collect from anomaly metrics
            if "anomaly_score" in seo.anomaly_metrics:
                score = seo.anomaly_metrics["anomaly_score"]
                if isinstance(score, (int, float)):
                    valid_nums.add(round(float(score), 2))

        # Collect numbers from tool execution traces
        for step in tool_results:
            result = step.get("result")
            if isinstance(result, list):
                for item in result:
                    if isinstance(item, dict):
                        for v in item.values():
                            if isinstance(v, (int, float)):
                                valid_nums.add(round(float(v), 2))
                                valid_nums.add(round(float(v), 1))

        return valid_nums

    @classmethod
    def verify(
        cls,
        response_text: str,
        seo: Optional[SEOModel] = None,
        tool_results: Optional[List[Dict[str, Any]]] = None,
        tolerance_pct: float = 5.0,
    ) -> GroundingReport:
        tool_results = tool_results or []
        extracted = cls.extract_numbers_from_text(response_text)

        # Filter out common formatting numbers (e.g. 1, 2, 3 in numbered lists)
        candidate_numbers = [n for n in extracted if n not in (1.0, 2.0, 3.0, 4.0, 5.0)]

        if not candidate_numbers:
            return GroundingReport(is_grounded=True, grounding_ratio=1.0, notes=["No significant numerical claims found."])

        evidence_numbers = cls.collect_evidence_numbers(seo, tool_results)

        verified = []
        unverified = []

        for num in candidate_numbers:
            # Check exact or percentage match within tolerance
            matched = False
            r_num = round(num, 2)
            if r_num in evidence_numbers or round(num, 1) in evidence_numbers or round(num, 0) in evidence_numbers:
                matched = True
            else:
                for ev in evidence_numbers:
                    if ev != 0 and abs(num - ev) / abs(ev) <= (tolerance_pct / 100.0):
                        matched = True
                        break

            if matched:
                verified.append(num)
            else:
                unverified.append(num)

        ratio = len(verified) / len(candidate_numbers) if candidate_numbers else 1.0
        is_grounded = ratio >= 0.70  # At least 70% of numerical citations must correlate with evidence

        return GroundingReport(
            is_grounded=is_grounded,
            verified_numbers=verified,
            unverified_numbers=unverified,
            grounding_ratio=round(ratio, 2),
            notes=[f"Verified {len(verified)}/{len(candidate_numbers)} claims."] if is_grounded else ["Unverified numerical claims detected."],
        )
