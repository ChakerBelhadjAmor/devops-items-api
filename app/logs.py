"""Structured logging: one JSON object per line."""
import json
import logging
from datetime import UTC, datetime

# Attributes every record has. Anything else was passed through `extra=`.
# uvicorn adds `color_message`, a duplicate of the message with ANSI codes.
_STANDARD_ATTRS = {*vars(logging.makeLogRecord({})), "message", "asctime", "color_message"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        entry.update({k: v for k, v in vars(record).items() if k not in _STANDARD_ATTRS})
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)
