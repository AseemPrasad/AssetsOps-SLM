from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from database.connection import get_db
from packages.config import settings
from packages.slm_runtime.provider import get_slm_provider

router = APIRouter(tags=["Health"])


@router.get("/health")
@router.get("/healthz")
@router.get("/livez")
async def health_check(db: AsyncSession = Depends(get_db)):
    db_ok = False
    try:
        res = await db.execute(text("SELECT 1"))
        db_ok = res.scalar() == 1
    except Exception:
        db_ok = False

    slm_provider = get_slm_provider()
    slm_ok = await slm_provider.health_check()

    return {
        "status": "HEALTHY" if (db_ok and slm_ok) else "DEGRADED",
        "service": "edge-api",
        "version": settings.VERSION,
        "database": "connected" if db_ok else "disconnected",
        "slm_provider": settings.SLM_PROVIDER,
        "slm_healthy": slm_ok,
    }


@router.get("/readyz")
async def readiness_check(db: AsyncSession = Depends(get_db)):
    res = await db.execute(text("SELECT 1"))
    return {"ready": res.scalar() == 1}
