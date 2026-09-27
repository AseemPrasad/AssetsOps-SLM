import json
import logging
from typing import List

try:
    import paho.mqtt.client as mqtt
except ImportError:
    mqtt = None

from apps.simulator.engine import SimulatedTelemetryPoint
from packages.config import settings

logger = logging.getLogger("assetops.simulator.mqtt")


class MQTTPublisher:
    def __init__(self, host: str = settings.MQTT_BROKER_HOST, port: int = settings.MQTT_BROKER_PORT):
        self.host = host
        self.port = port
        self.client = mqtt.Client() if mqtt else None
        self._connected = False

    def connect(self) -> bool:
        if not self.client:
            logger.warning("paho-mqtt is not installed. Operating in offline mode.")
            return False

        try:
            self.client.connect(self.host, self.port, keepalive=60)
            self.client.loop_start()
            self._connected = True
            logger.info(f"Connected to MQTT broker at {self.host}:{self.port}")
            return True
        except Exception as e:
            logger.warning(f"MQTT connection failed ({e}). Proceeding in offline mode.")
            self._connected = False
            return False

    def publish_points(self, points: List[SimulatedTelemetryPoint]) -> int:
        if not self._connected or not self.client:
            return 0

        published_count = 0
        for pt in points:
            topic = f"{settings.MQTT_TOPIC_PREFIX}/{pt.zone_id}/{pt.asset_id}"
            payload = json.dumps(
                {
                    "schema_version": "1.0.0",
                    "sensor_id": pt.sensor_id,
                    "asset_id": pt.asset_id,
                    "zone_id": pt.zone_id,
                    "timestamp": pt.timestamp.isoformat(),
                    "metric": pt.metric_name,
                    "value": pt.value,
                    "unit": pt.unit,
                    "quality": "good",
                    "source": "simulator",
                }
            )
            res = self.client.publish(topic, payload)
            if res.rc == mqtt.MQTT_ERR_SUCCESS:
                published_count += 1

        return published_count

    def disconnect(self) -> None:
        if self._connected and self.client:
            self.client.loop_stop()
            self.client.disconnect()
            self._connected = False
