import logging
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.connection import get_db
from models.db import AuditRecord as AuditLog
from packages.audit.audit_logger import AuditLogger
from packages.auth.security import UserRole
from packages.config import settings

logger = logging.getLogger("assetops.edge_api.governance")
audit_logger = AuditLogger()

router = APIRouter(prefix="/governance", tags=["Governance & Audit"])


@router.get("/audit/verify")
async def verify_audit_chain_endpoint(
    start_id: str = Query(None),
    end_id: str = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Endpoint for verifying audit chain tamper-evidence."""
    try:
        res = await audit_logger.verify_chain_integrity(db, start_id=start_id, end_id=end_id)
        return res
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Audit chain verification failed: {str(e)}",
        )


@router.get("/audit/export")
async def export_audit_jsonl_endpoint(db: AsyncSession = Depends(get_db)):
    """Exports audit logs to JSONL format."""
    jsonl_content = await audit_logger.export_to_jsonl(db)
    return Response(content=jsonl_content, media_type="application/x-jsonlines")


@router.get("/metrics")
async def get_prometheus_metrics():
    """Exposes standard Prometheus scrape endpoint."""
    from packages.observability.metrics import get_prometheus_metrics_payload
    content, media_type = get_prometheus_metrics_payload()
    return Response(content=content, media_type=media_type)


@router.post("/simulate_fault")
async def simulate_fault_endpoint(fault_type: str, enabled: bool):
    """Fault injection endpoint for offline resilience testing."""
    from packages.observability.fault_injector import fault_injector
    fault_injector.set_fault(fault_type, enabled)
    return {"fault_type": fault_type, "enabled": enabled, "status": "FAULT_INJECTED"}


@router.get("/metrics/dashboard")
async def get_metrics_dashboard(db: AsyncSession = Depends(get_db)):
    """
    Computes system governance metrics:
    - total investigations
    - fallbacks count & rate
    - tool-call failure rate
    - model failure rate
    - average & p95 latency
    - model version usage breakdown
    """
    stmt = select(AuditLog).where(AuditLog.action == "INVESTIGATE_ASSET")
    res = await db.execute(stmt)
    records = list(res.scalars().all())

    total_investigations = len(records)
    if total_investigations == 0:
        return {
            "total_investigations": 0,
            "fallback_count": 0,
            "fallback_rate_pct": 0.0,
            "tool_call_failures": 0,
            "model_failures": 0,
            "avg_latency_ms": 0.0,
            "p95_latency_ms": 0.0,
            "model_version_usage": {},
        }

    fallback_count = 0
    tool_failures = 0
    model_failures = 0
    latencies: list[float] = []
    model_usage: Dict[str, int] = {}

    for r in records:
        payload = r.result_payload or {}
        is_fb = payload.get("fallback", False)
        if is_fb:
            fallback_count += 1
            if payload.get("error_status"):
                model_failures += 1

        lat = payload.get("total_latency_ms") or payload.get("latency_ms") or 0.0
        latencies.append(lat)

        model_ver = payload.get("model_version", "unknown")
        model_usage[model_ver] = model_usage.get(model_ver, 0) + 1

        tool_calls = payload.get("tool_calls") or []
        for tc in tool_calls:
            if isinstance(tc, dict) and tc.get("status") == "FAILED":
                tool_failures += 1

    latencies.sort()
    avg_lat = round(sum(latencies) / len(latencies), 2)
    p95_idx = int(len(latencies) * 0.95)
    p95_lat = round(latencies[p95_idx] if p95_idx < len(latencies) else latencies[-1], 2)

    return {
        "total_investigations": total_investigations,
        "fallback_count": fallback_count,
        "fallback_rate_pct": round((fallback_count / total_investigations) * 100.0, 2),
        "tool_call_failures": tool_failures,
        "model_failures": model_failures,
        "avg_latency_ms": avg_lat,
        "p95_latency_ms": p95_lat,
        "model_version_usage": model_usage,
        "retention_policy": f"{settings.AUDIT_RETENTION_DAYS} days (append-only)",
    }
