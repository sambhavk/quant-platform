"""The stored calendar does not cover a requested range."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_CALENDAR_NOT_COVERED
from app.exceptions.domain_error import DomainError


class CalendarCoverageError(DomainError):
    code: ClassVar[str] = ERR_CALENDAR_NOT_COVERED
