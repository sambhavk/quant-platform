"""A period holding fewer trading days than the minimum."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_PERIOD_TOO_SHORT
from app.exceptions.domain_error import DomainError


class PeriodTooShortError(DomainError):
    code: ClassVar[str] = ERR_PERIOD_TOO_SHORT
