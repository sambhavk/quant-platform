"""A portfolio value series holds too few bars to measure."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_SERIES_TOO_SHORT
from app.exceptions.domain_error import DomainError


class InsufficientSeriesLengthError(DomainError):
    code: ClassVar[str] = ERR_SERIES_TOO_SHORT
