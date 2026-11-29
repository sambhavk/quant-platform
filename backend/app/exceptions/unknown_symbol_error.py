"""A symbol identifier resolves to no row."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_SYMBOL
from app.exceptions.domain_error import DomainError


class UnknownSymbolError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_SYMBOL
