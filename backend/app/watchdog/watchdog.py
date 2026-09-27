import time
import logging
from typing import Dict, Any
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.slm.provider import get_slm_provider

logger = logging.getLogger("assetops.watchdog")

class SystemWatchdog:
    """Monitors system health, SLM responsiveness, database availability, and audit chain state."""

    def __init__(self):
        self.total_requests: int = 0
        self.failed_requests: int = 0
        self.latency_samples: list[float] = []

    def record_request(self, latency_seconds: float, success: bool) -> None:
        self.total_requests += 1
        if not success:
            self.failed_requests += 1
        self.latency_samples.append(latency_seconds)
        if len(self.latency_samples) > 100:
            self.latency_samples.pop(0)

    @property
    def error_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.failed_requests / self.total_requests

    @property
    def avg_latency(self) -> float:
        if not self.latency_samples:
            return 0.0
        return sum(self.latency_samples) / len(self.latency_samples)

    async def get_health_status(self, db: AsyncSession) -> Dict[str, Any]:
        # 1. Database check
        db_healthy = False
        try:
            res = await db.execute(text("SELECT 1"))
            db_healthy = res.scalar() == 1
        except Exception as e:
            logger.error(f"Watchdog DB health check failed: {e}")

        # 2. SLM provider check
        slm_provider = get_slm_provider()
        slm_healthy = False
        try:
            slm_healthy = await slm_provider.health_check()
        except Exception:
            slm_healthy = False

        # 3. Fail-closed decision check
        fallback_active = not slm_healthy or self.error_rate > 0.25 or self.avg_latency > settings.SLM_TIMEOUT_SECONDS

        return {
            "system_status": "HEALTHY" if (db_healthy and not fallback_active) else "DEGRADED",
            "database_connected": db_healthy,
            "slm_provider": settings.SLM_PROVIDER,
            "slm_healthy": slm_healthy,
            "fallback_mode_active": fallback_active,
            "metrics": {
                "total_requests": self.total_requests,
                "error_rate": round(self.error_rate, 3),
                "avg_latency_seconds": round(self.avg_latency, 3)
            }
        }

global_watchdog = SystemWatchdog()
