"""Structured logging setup that never logs raw audio bytes or API secrets."""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import MutableMapping
from typing import Any

import structlog

_SECRET_PATTERN = re.compile(r"(AIza[0-9A-Za-z_\-]{20,}|Bearer\s+[0-9A-Za-z\.\-_]+)")
_SENSITIVE_KEYS = frozenset(
    {
        "api_key",
        "gemini_api_key",
        "authorization",
        "token",
        "secret",
        "password",
        "raw_audio",
        "pcm",
    }
)


def _redact_processor(
    _logger: Any, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    for key in list(event_dict.keys()):
        if key.lower() in _SENSITIVE_KEYS:
            event_dict[key] = "[REDACTED]"
        elif isinstance(event_dict[key], str):
            event_dict[key] = _SECRET_PATTERN.sub("[REDACTED]", event_dict[key])
        elif isinstance(event_dict[key], (bytes, bytearray)):
            event_dict[key] = f"<bytes:{len(event_dict[key])}>"
    return event_dict


def configure_logging(level: str = "INFO", log_format: str = "console") -> None:
    log_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
        force=True,
    )
    renderer: Any = (
        structlog.processors.JSONRenderer()
        if log_format == "json"
        else structlog.dev.ConsoleRenderer(colors=sys.stdout.isatty())
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redact_processor,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> Any:
    return structlog.get_logger(name)
