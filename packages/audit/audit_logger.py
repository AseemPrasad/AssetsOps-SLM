import asyncio
import hashlib
import json
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db import AuditRecord as AuditLog
from models.db import utc_now
from packages.config import AuditIntegrityError

GENESIS_HASH = "0" * 64

# Global write lock to serialize audit block creation and prevent blockchain forks under async concurrency
_AUDIT_WRITE_LOCK = asyncio.Lock()


class AuditLogger:
    def __init__(self):
        self._lock = _AUDIT_WRITE_LOCK
    @staticmethod
    def calculate_hash(
        prev_hash: str,
        actor_id: str,
        actor_role: str,
        action: str,
        resource: str,
        request_payload: Dict[str, Any],
        result_status: str,
        result_payload: Dict[str, Any],
        timestamp_str: Optional[str] = None,
    ) -> str:
        payload_str = json.dumps(
            {
                "prev_hash": prev_hash,
                "actor_id": actor_id,
                "actor_role": actor_role,
                "action": action,
                "resource": resource,
                "request_payload": request_payload,
                "result_status": result_status,
                "result_payload": result_payload,
            },
            sort_keys=True,
            default=str,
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
        async with self._lock:
            stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(1)
            res = await db.execute(stmt)
            last_log = res.scalar_one_or_none()

            prev_hash = last_log.current_hash if last_log else GENESIS_HASH
            now = utc_now()
            current_hash = self.calculate_hash(
                prev_hash=prev_hash,
                actor_id=actor_id,
                actor_role=actor_role,
                action=action,
                resource=resource,
                request_payload=request_payload,
                result_status=result_status,
                result_payload=result_payload,
            )

            log_record = AuditLog(
                record_id=f"AUD-{uuid.uuid4().hex[:12].upper()}",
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
            )

            db.add(log_record)
            await db.commit()
            await db.refresh(log_record)
            return log_record

    async def verify_chain_integrity(
        self, db: AsyncSession, start_id: Optional[str] = None, end_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Tamper-evident verification tool: verify_audit_chain(start, end)
        Detects:
        - modified record
        - deleted record
        - reordered record
        - broken chain link
        """
        stmt = select(AuditLog).order_by(AuditLog.id.asc())
        res = await db.execute(stmt)
        records = list(res.scalars().all())

        if not records:
            return {"status": "INTEGRATED", "verified_records": 0, "tampering_detected": False}

        expected_prev_hash = GENESIS_HASH

        for idx, rec in enumerate(records):
            if rec.prev_hash != expected_prev_hash:
                raise AuditIntegrityError(
                    f"Audit chain link broken at record index {idx} (Record ID: {rec.record_id}). Expected prev_hash: {expected_prev_hash}, got: {rec.prev_hash}"
                )

            recalculated = self.calculate_hash(
                prev_hash=rec.prev_hash,
                actor_id=rec.actor_id,
                actor_role=rec.actor_role,
                action=rec.action,
                resource=rec.resource,
                request_payload=rec.request_payload,
                result_status=rec.result_status,
                result_payload=rec.result_payload,
            )

            if recalculated != rec.current_hash:
                raise AuditIntegrityError(
                    f"Audit payload hash mismatch at record index {idx} (Record ID: {rec.record_id}). Payload modified!"
                )

            expected_prev_hash = rec.current_hash

        return {
            "status": "INTEGRATED",
            "verified_records": len(records),
            "tampering_detected": False,
            "head_hash": expected_prev_hash,
        }

    async def export_to_jsonl(self, db: AsyncSession) -> str:
        """Exports all audit records into reproducible JSONL format."""
        stmt = select(AuditLog).order_by(AuditLog.id.asc())
        res = await db.execute(stmt)
        records = list(res.scalars().all())

        lines = []
        for r in records:
            ts_str = r.timestamp.strftime("%Y-%m-%dT%H:%M:%S+00:00") if isinstance(r.timestamp, datetime) else str(r.timestamp)
            record_dict = {
                "audit_id": r.record_id,
                "timestamp": ts_str,
                "actor_id": r.actor_id,
                "actor_role": r.actor_role,
                "action": r.action,
                "resource": r.resource,
                "request_payload": r.request_payload,
                "result_status": r.result_status,
                "result_payload": r.result_payload,
                "prev_hash": r.prev_hash,
                "current_hash": r.current_hash,
            }
            lines.append(json.dumps(record_dict, sort_keys=True))

        return "\n".join(lines)
