import asyncio
import logging

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from apps.ingestion.buffer import BoundedLocalBuffer
from apps.ingestion.dead_letter import DeadLetterQueue
from apps.ingestion.deduplicator import TelemetryDeduplicator
from apps.ingestion.envelope import DataQualityError, SchemaError, TelemetryNormalizer
from database.connection import AsyncSessionLocal
from packages.config import settings

logger = logging.getLogger("assetops.ingestion.mqtt_service")


class MQTTIngestionService:
    def __init__(self, host: str = settings.MQTT_BROKER_HOST, port: int = settings.MQTT_BROKER_PORT):
        self.host = host
        self.port = port
        if mqtt and hasattr(mqtt, "CallbackAPIVersion"):
            self.client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
        elif mqtt:
            self.client = mqtt.Client()
        else:
            self.client = None
        self.dlq = DeadLetterQueue()
        self.deduplicator = TelemetryDeduplicator()
        self.buffer = BoundedLocalBuffer()
        self._connected = False
        self._loop = None

    def start(self) -> None:
        if not self.client:
            logger.warning("paho-mqtt is not installed. MQTT Ingestion Service operating in offline mode.")
            return

        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            self._loop = None

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        try:
            self.client.connect(self.host, self.port, keepalive=60)
            self.client.loop_start()
            self._connected = True
            logger.info(f"MQTT Ingestion Service connected to {self.host}:{self.port}")
        except Exception as e:
            logger.warning(f"MQTT connection failed ({e}). Auto-reconnect enabled.")
            self._connected = False

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self._connected = True
            topic = f"{settings.MQTT_TOPIC_PREFIX}/#"
            self.client.subscribe(topic)
            logger.info(f"Subscribed to MQTT topic pattern: {topic}")
        else:
            self._connected = False

    def _on_disconnect(self, client, userdata, rc):
        self._connected = False
        logger.warning("MQTT disconnected. Attempting auto-reconnect...")

    def _on_message(self, client, userdata, msg):
        raw = msg.payload
        asyncio.run_coroutine_threadsafe(self.process_raw_message(raw), asyncio.get_event_loop())

    async def process_raw_message(self, raw_payload: str | bytes) -> bool:
        async with AsyncSessionLocal() as session:
            try:
                envelope = TelemetryNormalizer.parse_and_normalize(raw_payload)
            except (SchemaError, DataQualityError) as err:
                await self.dlq.record_malformed_message(
                    db=session,
                    raw_payload=raw_payload,
                    error_type=err.__class__.__name__,
                    error_details=str(err),
                    source="mqtt",
                )
                return False

            if self.deduplicator.is_duplicate(envelope):
                logger.info(f"Skipping duplicate message for {envelope.asset_id}:{envelope.sensor_id}")
                return True

            self.buffer.enqueue(envelope)
            await self.buffer.flush(session)
            return True

    def stop(self) -> None:
        if self._connected and self.client:
            self.client.loop_stop()
            self.client.disconnect()
            self._connected = False
