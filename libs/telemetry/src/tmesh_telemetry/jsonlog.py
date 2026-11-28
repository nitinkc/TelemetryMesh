"""Structured JSON logging with OTel trace-context injection."""

import json
import logging
import os
from datetime import UTC, datetime

from opentelemetry import trace

TRACE_LEVEL = 5
logging.addLevelName(TRACE_LEVEL, "TRACE")


def _trace(self, message, *args, **kwargs):
    if self.isEnabledFor(TRACE_LEVEL):
        self._log(TRACE_LEVEL, message, args, **kwargs)


logging.Logger.trace = _trace  # type: ignore[attr-defined]


class JsonFormatter(logging.Formatter):
    """Emit one JSON object per line, enriched with the active span context."""

    def format(self, record: logging.LogRecord) -> str:
        ctx = trace.get_current_span().get_span_context()
        doc = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "service.name": os.getenv("OTEL_SERVICE_NAME", "unknown"),
            "trace_id": f"{ctx.trace_id:032x}" if ctx.is_valid else None,
            "span_id": f"{ctx.span_id:016x}" if ctx.is_valid else None,
            "message": record.getMessage(),
            "pod_name": os.getenv("POD_NAME", "local"),
            "logger": record.name,
        }
        if record.exc_info:
            doc["exception"] = self.formatException(record.exc_info)
        return json.dumps(doc)


def parse_level(level: str) -> int:
    """Parse a level name (TRACE/DEBUG/INFO/WARN/ERROR) to a logging level."""
    if level.upper() == "TRACE":
        return TRACE_LEVEL
    return logging.getLevelName(level.upper()) or logging.INFO
