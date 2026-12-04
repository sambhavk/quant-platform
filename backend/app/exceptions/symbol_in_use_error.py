"""The symbol is referenced by a strategy and cannot be deleted."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_SYMBOL_IN_USE
from app.exceptions.domain_error import DomainError


class SymbolInUseError(DomainError):
    code: ClassVar[str] = ERR_SYMBOL_IN_USE
