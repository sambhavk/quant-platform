"""A timeframe has no registered repository or vendor support."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNSUPPORTED_TIMEFRAME
from app.exceptions.domain_error import DomainError


class UnsupportedTimeframeError(DomainError):
    code: ClassVar[str] = ERR_UNSUPPORTED_TIMEFRAME
