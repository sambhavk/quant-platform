"""A named period asked of a strategy version that does not hold one."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_PERIOD_NOT_APPLICABLE
from app.exceptions.domain_error import DomainError


class PeriodNotApplicableError(DomainError):
    code: ClassVar[str] = ERR_PERIOD_NOT_APPLICABLE
