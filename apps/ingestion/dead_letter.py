import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from models.db import DeadLetterMessage

logger = logging.getLogger("assetops.ingestion.dlq")


class DeadLetterQueue:
    """Handles malformed payloads by routing them to persistent DLQ table without crashing ingestion."""

    async def record_malformed_message(
        self, db: AsyncSession, raw_payload: str | bytes, error_type: str, error_details: str, source: str = "mqtt"
    ) -> DeadLetterMessage:
        if isinstance(raw_payload, bytes):
            try:
                raw_payload = raw_payload.decode("utf-8")
            except Exception:
                raw_payload = str(raw_payload)

        dlq_msg = DeadLetterMessage(
            dlq_id=f"DLQ-{uuid.uuid4().hex[:12].upper()}",
            timestamp=datetime.now(timezone.utc),
            source=source,
            error_type=error_type,
            error_details=error_details,
            raw_payload=raw_payload,
        )
        try:
            db.add(dlq_msg)
            await db.commit()
            await db.refresh(dlq_msg)
            logger.warning(f"Recorded malformed payload in DLQ ({dlq_msg.dlq_id}): {error_type} - {error_details}")
            return dlq_msg
        except Exception as e:
            logger.error(f"Failed to persist DLQ record to database: {e}")
            await db.rollback()
            return dlq_msg
