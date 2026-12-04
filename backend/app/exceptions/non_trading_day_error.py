"""A period bound that is not a stored trading day."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_PERIOD_NOT_TRADING_DAY
from app.exceptions.domain_error import DomainError


class NonTradingDayError(DomainError):
    code: ClassVar[str] = ERR_PERIOD_NOT_TRADING_DAY
