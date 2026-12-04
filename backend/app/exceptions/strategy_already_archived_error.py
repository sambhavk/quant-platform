"""The strategy carries an archived_at already; archiving is one-way."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_STRATEGY_ALREADY_ARCHIVED
from app.exceptions.domain_error import DomainError


class StrategyAlreadyArchivedError(DomainError):
    code: ClassVar[str] = ERR_STRATEGY_ALREADY_ARCHIVED
