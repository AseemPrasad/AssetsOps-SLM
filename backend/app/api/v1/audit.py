from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.database import get_db
from backend.app.db.models import AuditLog
from backend.app.audit.audit_logger import AuditLogger

router = APIRouter(prefix="/audit", tags=["Audit"])
audit_logger = AuditLogger()

@router.get("/logs")
async def get_audit_logs(limit: int = 50, db: AsyncSession = Depends(get_db)):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    res = await db.execute(stmt)
    records = list(res.scalars().all())
    return [
        {
            "log_id": r.log_id,
            "timestamp": r.timestamp.isoformat(),
            "actor_id": r.actor_id,
            "actor_role": r.actor_role,
            "action": r.action,
            "resource": r.resource,
            "request_payload": r.request_payload,
            "result_status": r.result_status,
            "prev_hash": r.prev_hash,
            "current_hash": r.current_hash,
            "synced": r.synced
        }
        for r in records
    ]

@router.get("/verify")
async def verify_audit_chain(db: AsyncSession = Depends(get_db)):
    try:
        res = await audit_logger.verify_chain_integrity(db)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
