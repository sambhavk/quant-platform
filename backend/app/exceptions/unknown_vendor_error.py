"""A vendor key has no registered price source."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_VENDOR
from app.exceptions.domain_error import DomainError


class UnknownVendorError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_VENDOR
