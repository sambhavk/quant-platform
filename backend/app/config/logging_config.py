"""structlog configuration (S-15.1). JSON by default; text for a terminal."""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog

from app.config.settings import Settings

LOG_FORMAT_JSON = "json"
REDACTED_URL_TEMPLATE = "{scheme}://{host}/{database}"


def configure_logging(settings: Settings) -> None:
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level),
        force=True,
    )
    shared: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    renderer: Any = (
        structlog.processors.JSONRenderer()
        if settings.log_format == LOG_FORMAT_JSON
        else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[*shared, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, settings.log_level)),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def redact_database_url(url: str) -> str:
    """Logs carry the scheme, host and database name only, never credentials."""
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    return REDACTED_URL_TEMPLATE.format(
        scheme=parts.scheme,
        host=parts.hostname or "",
        database=parts.path.lstrip("/"),
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)  # type: ignore[no-any-return]
