"""A trade reached the cost model with a non-positive share count."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INVALID_TRADE_SIZE
from app.exceptions.domain_error import DomainError


class InvalidTradeSizeError(DomainError):
    code: ClassVar[str] = ERR_INVALID_TRADE_SIZE
