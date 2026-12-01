"""The vendor has no bars for that symbol."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_VENDOR_SYMBOL
from app.exceptions.domain_error import DomainError


class UnknownVendorSymbolError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_VENDOR_SYMBOL
