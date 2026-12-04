"""An exchange cannot build a vendor symbol for that vendor."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNSUPPORTED_VENDOR
from app.exceptions.domain_error import DomainError


class UnsupportedVendorError(DomainError):
    code: ClassVar[str] = ERR_UNSUPPORTED_VENDOR
