"""A trade falls on a date that has no price row."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_TRADE_PRICE_MISSING
from app.exceptions.domain_error import DomainError


class TradePriceMissingError(DomainError):
    code: ClassVar[str] = ERR_TRADE_PRICE_MISSING
