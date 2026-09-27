import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional


class StructuredJsonFormatter(logging.Formatter):
    """
    Production Structured JSON Log Formatter.
    Outputs:
    - timestamp (ISO 8601 UTC)
    - level
    - service
    - message
    - request_id
    - trace_id / correlation_id
    - asset_id / event_id (when available)
    - extra contextual fields
    """

    def __init__(self, service_name: str = "assetops-slm-edge"):
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        log_obj: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": getattr(record, "service", self.service_name),
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Contextual trace / correlation metadata
        for field in ("request_id", "trace_id", "correlation_id", "asset_id", "event_id", "operator_id", "model_version"):
            if hasattr(record, field):
                log_obj[field] = getattr(record, field)

        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_obj)


def setup_structured_logging(service_name: str = "assetops-slm-edge", log_level: int = logging.INFO) -> None:
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredJsonFormatter(service_name=service_name))

    # Replace existing handlers
    root_logger.handlers = [handler]
