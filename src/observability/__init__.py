"""Structured logging configuration."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone


class _JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info and record.exc_info[0] is not None:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry, ensure_ascii=False)


def setup_logging(level: str | None = None) -> None:
    """Configure the root logger with JSON structured output."""
    if level is None:
        from src.config import get_settings
        level = get_settings().log_level

    root = logging.getLogger()
    root.setLevel(level.upper())

    if not any(isinstance(h, logging.StreamHandler) and isinstance(h.formatter, _JsonFormatter) for h in root.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonFormatter())
        root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger."""
    root = logging.getLogger()
    if not root.handlers:
        setup_logging()
    return logging.getLogger(name)
