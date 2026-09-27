from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.database import get_db
from backend.app.watchdog.watchdog import global_watchdog

router = APIRouter(prefix="/health", tags=["Health"])

@router.get("")
async def get_system_health(db: AsyncSession = Depends(get_db)):
    health = await global_watchdog.get_health_status(db)
    return health
