import json
import logging
import os
import sys
from datetime import datetime, timezone


_SENSITIVE_KEYS = ("password", "secret", "token", "authorization", "api_key", "service_role")
_STRUCTURED_FIELDS = (
    "env",
    "db_backend",
    "storage_backend",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "request_id",
    "error_type",
)


def _redact(data: dict) -> dict:
    clean = {}
    for k, v in data.items():
        if any(s in k.lower() for s in _SENSITIVE_KEYS):
            clean[k] = "[REDACTED]"
        else:
            clean[k] = v
    return clean


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for field in _STRUCTURED_FIELDS:
            val = getattr(record, field, None)
            if val is not None:
                payload[field] = val
        extra = getattr(record, "extra_data", None)
        if isinstance(extra, dict):
            payload.update(_redact(extra))
        return json.dumps(payload)


def configure_logging() -> logging.Logger:
    logger = logging.getLogger("swapnest")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    logger.propagate = False
    return logger
