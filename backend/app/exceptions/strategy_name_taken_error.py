"""Another active strategy already carries that name."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_STRATEGY_NAME_TAKEN
from app.exceptions.domain_error import DomainError


class StrategyNameTakenError(DomainError):
    code: ClassVar[str] = ERR_STRATEGY_NAME_TAKEN
