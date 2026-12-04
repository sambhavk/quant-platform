"""An order would drive cash below zero and negative cash is not allowed."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INSUFFICIENT_CASH
from app.exceptions.domain_error import DomainError


class InsufficientCashError(DomainError):
    code: ClassVar[str] = ERR_INSUFFICIENT_CASH
