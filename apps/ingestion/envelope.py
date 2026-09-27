import json
from datetime import datetime, timedelta, timezone
from typing import Tuple

from packages.config import AssetOpsBaseError
from packages.schemas.canonical import CanonicalTelemetryEnvelope


class TransportError(AssetOpsBaseError):
    """Raised when transport/MQTT connection drops or times out."""

    pass


class SchemaError(AssetOpsBaseError):
    """Raised when JSON parsing fails or payload violates envelope schema."""

    pass


class DataQualityError(AssetOpsBaseError):
    """Raised when telemetry point has invalid timestamp, stale value, or bad quality flag."""

    pass


class StorageError(AssetOpsBaseError):
    """Raised when database write or persistence fails."""

    pass


UNIT_CONVERSIONS = {
    "in/s": ("mm/s", lambda v: v * 25.4),
    "ft/s": ("mm/s", lambda v: v * 304.8),
    "°f": ("°C", lambda v: (v - 32.0) * (5.0 / 9.0)),
    "degf": ("°C", lambda v: (v - 32.0) * (5.0 / 9.0)),
    "f": ("°C", lambda v: (v - 32.0) * (5.0 / 9.0)),
    "k": ("°C", lambda v: v - 273.15),
    "psi": ("bar", lambda v: v * 0.0689476),
    "kpa": ("bar", lambda v: v / 100.0),
}


class TelemetryNormalizer:
    @staticmethod
    def normalize_unit(value: float, unit: str) -> Tuple[float, str]:
        unit_clean = unit.strip().lower()
        if unit_clean in UNIT_CONVERSIONS:
            target_unit, conv_func = UNIT_CONVERSIONS[unit_clean]
            return round(conv_func(value), 4), target_unit
        return round(value, 4), unit

    @staticmethod
    def validate_timestamp(ts: datetime) -> None:
        now = datetime.now(timezone.utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        if ts > now + timedelta(minutes=5):
            raise DataQualityError(f"Timestamp '{ts.isoformat()}' is in the future.")
        if ts < now - timedelta(days=30):
            raise DataQualityError(f"Timestamp '{ts.isoformat()}' is older than max retention threshold (30 days).")

    @classmethod
    def parse_and_normalize(cls, raw_payload: str | bytes) -> CanonicalTelemetryEnvelope:
        try:
            if isinstance(raw_payload, bytes):
                raw_payload = raw_payload.decode("utf-8")
            data = json.loads(raw_payload)
        except Exception as e:
            raise SchemaError(f"Failed to parse raw payload JSON: {e}")

        try:
            # Flexible field mapping for legacy payload compatibility
            if "metric_name" in data and "metric" not in data:
                data["metric"] = data["metric_name"]
            if "equipment_id" in data and "asset_id" not in data:
                data["asset_id"] = data["equipment_id"]
            if "sensor_id" not in data:
                data["sensor_id"] = f"SENS-{data.get('metric', 'GENERIC')[:3].upper()}-{data.get('asset_id', 'ASSET')}"

            envelope = CanonicalTelemetryEnvelope(**data)
        except Exception as e:
            raise SchemaError(f"Payload validation failed against CanonicalTelemetryEnvelope: {e}")

        cls.validate_timestamp(envelope.timestamp)

        norm_value, norm_unit = cls.normalize_unit(envelope.value, envelope.unit)
        envelope.value = norm_value
        envelope.unit = norm_unit

        return envelope
