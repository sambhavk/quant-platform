"""A symbol's leading empty rows exceed the listing lag."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INSUFFICIENT_HISTORY
from app.exceptions.domain_error import DomainError


class InsufficientPriceHistoryError(DomainError):
    code: ClassVar[str] = ERR_INSUFFICIENT_HISTORY
