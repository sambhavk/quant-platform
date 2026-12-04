"""A trading-day shift leaves the stored calendar."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_CALENDAR_RANGE
from app.exceptions.domain_error import DomainError


class CalendarRangeError(DomainError):
    code: ClassVar[str] = ERR_CALENDAR_RANGE
