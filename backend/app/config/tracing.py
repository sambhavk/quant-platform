"""Tracing seam (S-15.3). Phase 1 installs a no-op tracer; a later
OpenTelemetry exporter is a change inside this one function."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from app.config.settings import Settings

_IS_TRACING_ENABLED = False


def configure_tracing(settings: Settings) -> None:
    """Phase 1 records nothing. The argument is the seam a later exporter reads."""
    del settings


@contextmanager
def traced_span(name: str) -> Iterator[None]:
    del name
    yield
