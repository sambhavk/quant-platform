"""A symbol does not match its exchange's format."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INVALID_SYMBOL_FORMAT
from app.exceptions.domain_error import DomainError


class InvalidSymbolFormatError(DomainError):
    code: ClassVar[str] = ERR_INVALID_SYMBOL_FORMAT
