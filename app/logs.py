"""Structured logging: one JSON object per line, linked to the current trace."""
import json
import logging
import os
import sys
import time
from datetime import UTC, datetime

from opentelemetry import trace

# Anything not in here was passed through `extra=` (uvicorn adds `color_message`).
_STANDARD_ATTRS = {*vars(logging.makeLogRecord({})), "message", "asctime", "color_message"}
PROBE_PATHS = {"/health", "/metrics"}  # polled constantly: kept out of logs and traces

logger = logging.getLogger(__name__)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        span = trace.get_current_span().get_span_context()
        if span.is_valid:
            entry["trace_id"] = trace.format_trace_id(span.trace_id)
            entry["span_id"] = trace.format_span_id(span.span_id)
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS:
                entry.setdefault(key, value)  # core fields and trace ids win
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.getLogger().handlers = [handler]
    logging.getLogger().setLevel(os.getenv("LOG_LEVEL", "INFO").upper())
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):  # drop plain-text handlers
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    logging.getLogger("uvicorn.access").disabled = True  # replaced by log_requests


async def log_requests(request, call_next):
    if request.url.path in PROBE_PATHS:
        return await call_next(request)
    fields = {"method": request.method, "path": request.url.path}
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        fields |= {"status": 500, "duration_ms": _elapsed_ms(start)}
        logger.exception("request failed", extra=fields)
        raise
    fields |= {"status": response.status_code, "duration_ms": _elapsed_ms(start)}
    logger.info("request", extra=fields)
    return response


def _elapsed_ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)
