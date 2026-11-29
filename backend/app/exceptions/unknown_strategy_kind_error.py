"""A strategy kind has no registered definition."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_STRATEGY_KIND
from app.exceptions.domain_error import DomainError


class UnknownStrategyKindError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_STRATEGY_KIND
