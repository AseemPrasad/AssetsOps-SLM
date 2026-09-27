import hashlib
import json
import uuid
from typing import Any, Dict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db import AuditLog, utc_now
from packages.config import AuditIntegrityError

GENESIS_HASH = "0" * 64


class AuditLogger:
    @staticmethod
    def calculate_hash(
        prev_hash: str,
        timestamp_str: str,
        actor_id: str,
        actor_role: str,
        action: str,
        resource: str,
        request_payload: Dict[str, Any],
        result_status: str,
        result_payload: Dict[str, Any],
    ) -> str:
        payload_str = json.dumps(
            {
                "prev_hash": prev_hash,
                "timestamp": timestamp_str,
                "actor_id": actor_id,
                "actor_role": actor_role,
                "action": action,
                "resource": resource,
                "request_payload": request_payload,
                "result_status": result_status,
                "result_payload": result_payload,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload_str.encode("utf-8")).hexdigest()

    async def log_event(
        self,
        db: AsyncSession,
        actor_id: str,
        actor_role: str,
        action: str,
        resource: str,
        request_payload: Dict[str, Any],
        result_status: str,
        result_payload: Dict[str, Any],
    ) -> AuditLog:
        stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(1)
        res = await db.execute(stmt)
        last_log = res.scalar_one_or_none()

        prev_hash = last_log.current_hash if last_log else GENESIS_HASH
        now = utc_now()
        ts_str = now.isoformat()

        current_hash = self.calculate_hash(
            prev_hash=prev_hash,
            timestamp_str=ts_str,
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            resource=resource,
            request_payload=request_payload,
            result_status=result_status,
            result_payload=result_payload,
        )

        log_record = AuditLog(
            log_id=f"AUD-{uuid.uuid4().hex[:12].upper()}",
            timestamp=now,
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            resource=resource,
            request_payload=request_payload,
            result_status=result_status,
            result_payload=result_payload,
            prev_hash=prev_hash,
            current_hash=current_hash,
            synced=False,
        )

        db.add(log_record)
        await db.commit()
        await db.refresh(log_record)
        return log_record

    async def verify_chain_integrity(self, db: AsyncSession) -> Dict[str, Any]:
        stmt = select(AuditLog).order_by(AuditLog.id.asc())
        res = await db.execute(stmt)
        records = list(res.scalars().all())

        if not records:
            return {"status": "INTEGRATED", "verified_records": 0, "tampering_detected": False}

        expected_prev_hash = GENESIS_HASH

        for idx, rec in enumerate(records):
            if rec.prev_hash != expected_prev_hash:
                raise AuditIntegrityError(f"Audit chain link broken at record index {idx} (Log ID: {rec.log_id}).")

            recalculated = self.calculate_hash(
                prev_hash=rec.prev_hash,
                timestamp_str=rec.timestamp.isoformat(),
                actor_id=rec.actor_id,
                actor_role=rec.actor_role,
                action=rec.action,
                resource=rec.resource,
                request_payload=rec.request_payload,
                result_status=rec.result_status,
                result_payload=rec.result_payload,
            )

            if recalculated != rec.current_hash:
                raise AuditIntegrityError(f"Audit payload hash mismatch at record index {idx} (Log ID: {rec.log_id}).")

            expected_prev_hash = rec.current_hash

        return {
            "status": "INTEGRATED",
            "verified_records": len(records),
            "tampering_detected": False,
            "head_hash": expected_prev_hash,
        }
