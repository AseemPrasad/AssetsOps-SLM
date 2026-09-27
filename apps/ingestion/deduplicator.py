import hashlib
from typing import Set

from packages.schemas.canonical import CanonicalTelemetryEnvelope


class TelemetryDeduplicator:
    """Tracks telemetry signature hashes to detect and skip duplicate messages."""

    def __init__(self, max_history: int = 10000):
        self.max_history = max_history
        self._seen_hashes: Set[str] = set()
        self._hash_order: list[str] = []

    def get_signature(self, envelope: CanonicalTelemetryEnvelope) -> str:
        sig_str = f"{envelope.asset_id}:{envelope.sensor_id}:{envelope.metric}:{envelope.timestamp.isoformat()}:{envelope.value}"
        return hashlib.sha256(sig_str.encode("utf-8")).hexdigest()

    def is_duplicate(self, envelope: CanonicalTelemetryEnvelope) -> bool:
        sig = self.get_signature(envelope)
        if sig in self._seen_hashes:
            return True

        self._seen_hashes.add(sig)
        self._hash_order.append(sig)

        if len(self._hash_order) > self.max_history:
            oldest = self._hash_order.pop(0)
            self._seen_hashes.discard(oldest)

        return False
