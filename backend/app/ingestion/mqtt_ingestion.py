import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.models import Telemetry
from backend.app.simulator.telemetry_simulator import TelemetryPoint

logger = logging.getLogger("assetops.ingestion")

class MQTTTelemetryProcessor:
    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def process_payload(self, raw_payload: str | bytes) -> Optional[Telemetry]:
        """Validate, parse, and persist incoming MQTT telemetry payload."""
        try:
            if isinstance(raw_payload, bytes):
                raw_payload = raw_payload.decode("utf-8")
            
            data = json.loads(raw_payload)
            point = TelemetryPoint(**data)

            telemetry_record = Telemetry(
                equipment_id=point.equipment_id,
                timestamp=point.timestamp,
                metric_name=point.metric_name,
                value=point.value,
                unit=point.unit,
                raw_metadata=point.raw_metadata
            )
            self.db.add(telemetry_record)
            await self.db.commit()
            await self.db.refresh(telemetry_record)
            return telemetry_record
        except Exception as e:
            logger.error(f"Failed to process telemetry payload: {e}")
            await self.db.rollback()
            return None
