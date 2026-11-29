"""A built share delta is not a whole number of shares."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_NON_INTEGRAL_TRADE
from app.exceptions.domain_error import DomainError


class NonIntegralTradeError(DomainError):
    code: ClassVar[str] = ERR_NON_INTEGRAL_TRADE
