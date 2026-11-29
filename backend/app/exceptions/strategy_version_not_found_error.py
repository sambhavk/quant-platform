"""A strategy version identifier resolves to no row."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_STRATEGY_VERSION_NOT_FOUND
from app.exceptions.domain_error import DomainError


class StrategyVersionNotFoundError(DomainError):
    code: ClassVar[str] = ERR_STRATEGY_VERSION_NOT_FOUND
