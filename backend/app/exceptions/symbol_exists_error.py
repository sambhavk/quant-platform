"""That symbol already exists on that exchange."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_SYMBOL_EXISTS
from app.exceptions.domain_error import DomainError


class SymbolExistsError(DomainError):
    code: ClassVar[str] = ERR_SYMBOL_EXISTS
