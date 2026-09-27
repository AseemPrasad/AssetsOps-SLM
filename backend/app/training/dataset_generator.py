import json
from typing import List, Dict, Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.models import ModelFeedback, AuditLog

class ModelTrainingDatasetGenerator:
    """
    Extracts high-quality operator feedback and verified investigation traces to produce
    supervised fine-tuning (SFT) and Direct Preference Optimization (DPO) datasets for SLM LoRA training.
    """

    async def export_sft_dataset(self, db: AsyncSession) -> List[Dict[str, Any]]:
        # Query positive feedback records (rating >= 4 or thumbs_up = True)
        stmt = select(ModelFeedback).where(ModelFeedback.thumbs_up == True)
        res = await db.execute(stmt)
        positive_feedback = list(res.scalars().all())

        sft_records: List[Dict[str, Any]] = []

        for fb in positive_feedback:
            # Query corresponding audit log
            audit_stmt = select(AuditLog).where(AuditLog.log_id == fb.investigation_id)
            audit_res = await db.execute(audit_stmt)
            log = audit_res.scalar_one_or_none()

            if log and log.result_payload and "final_response" in log.result_payload:
                sft_records.append({
                    "instruction": log.request_payload.get("user_query", "Investigate asset anomaly."),
                    "input": json.dumps(log.request_payload.get("evidence_summary", {})),
                    "output": log.result_payload.get("final_response", "")
                })

        return sft_records

    async def export_dpo_dataset(self, db: AsyncSession) -> List[Dict[str, Any]]:
        """Exports chosen vs rejected response pairs for DPO training."""
        stmt = select(ModelFeedback)
        res = await db.execute(stmt)
        feedback_items = list(res.scalars().all())

        dpo_records: List[Dict[str, Any]] = []

        # Group by evidence_id to match chosen vs rejected pairs
        by_evidence: Dict[str, List[ModelFeedback]] = {}
        for item in feedback_items:
            by_evidence.setdefault(item.evidence_id, []).append(item)

        for ev_id, items in by_evidence.items():
            pos = [i for i in items if i.thumbs_up]
            neg = [i for i in items if not i.thumbs_up]

            if pos and neg:
                dpo_records.append({
                    "evidence_id": ev_id,
                    "prompt": f"Investigate anomaly for evidence ID {ev_id}",
                    "chosen": pos[0].commentary or "High quality investigation",
                    "rejected": neg[0].commentary or "Low quality or hallucinated investigation"
                })

        return dpo_records
