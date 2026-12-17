"""Structured logging utilities for Hybrid Cinematic Engine."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from hce.core.config import LogFormat, LogLevel


class _JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line JSON objects for AI/tooling pipelines."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra_fields = getattr(record, "hce_fields", None)
        if isinstance(extra_fields, dict):
            payload["fields"] = extra_fields
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


class _TextLogFormatter(logging.Formatter):
    """Compact human-readable formatter writing cleanly to stderr."""

    def format(self, record: logging.LogRecord) -> str:
        base = f"[{record.levelname}] {record.name}: {record.getMessage()}"
        extra_fields = getattr(record, "hce_fields", None)
        if isinstance(extra_fields, dict) and extra_fields:
            serialized = " ".join(f"{k}={v!r}" for k, v in extra_fields.items())
            base = f"{base} | {serialized}"
        if record.exc_info:
            base = f"{base}\n{self.formatException(record.exc_info)}"
        return base


def configure_logging(
    level: LogLevel = "INFO",
    log_format: LogFormat = "text",
) -> logging.Logger:
    """Configure the root `hce` logger to emit to stderr (keeping stdout clean for CLI JSON)."""
    logger = logging.getLogger("hce")
    logger.setLevel(getattr(logging, level))
    logger.propagate = False

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(_JsonLogFormatter() if log_format == "json" else _TextLogFormatter())

    logger.handlers.clear()
    logger.addHandler(handler)
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced HCE logger."""
    if name == "hce" or name.startswith("hce."):
        return logging.getLogger(name)
    return logging.getLogger(f"hce.{name}")
