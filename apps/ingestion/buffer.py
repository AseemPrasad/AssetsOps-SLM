import logging
from collections import deque

from sqlalchemy.ext.asyncio import AsyncSession

from models.db import TelemetryPoint
from packages.schemas.canonical import CanonicalTelemetryEnvelope

logger = logging.getLogger("assetops.ingestion.buffer")


class BoundedLocalBuffer:
    """
    Bounded in-memory local buffer for storing validated telemetry points during database or network outages.
    Flushes buffered items to TimescaleDB/PostgreSQL when connection recovers.
    """

    def __init__(self, capacity: int = 5000):
        self.capacity = capacity
        self.buffer: deque[CanonicalTelemetryEnvelope] = deque(maxlen=capacity)

    def enqueue(self, envelope: CanonicalTelemetryEnvelope) -> bool:
        if len(self.buffer) >= self.capacity:
            logger.warning(f"Bounded buffer capacity reached ({self.capacity}). Dropping oldest item.")
        self.buffer.append(envelope)
        return True

    @property
    def size(self) -> int:
        return len(self.buffer)

    async def flush(self, db: AsyncSession) -> int:
        if not self.buffer:
            return 0

        flushed = 0
        items_to_process = list(self.buffer)

        try:
            for env in items_to_process:
                db_point = TelemetryPoint(
                    sensor_id=env.sensor_id,
                    asset_id=env.asset_id,
                    timestamp=env.timestamp,
                    metric_name=env.metric,
                    value=env.value,
                    unit=env.unit,
                    quality=env.quality.value,
                )
                db.add(db_point)
                flushed += 1

            await db.commit()
            # Clear flushed items from buffer
            for _ in range(flushed):
                self.buffer.popleft()
            logger.info(f"Successfully flushed {flushed} buffered telemetry items to database.")
            return flushed
        except Exception as e:
            logger.error(f"Failed to flush buffer to database: {e}")
            await db.rollback()
            return 0
