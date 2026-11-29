"""Two periods closer than the purge gap allows."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INSUFFICIENT_PURGE
from app.exceptions.domain_error import DomainError


class InsufficientPurgeError(DomainError):
    code: ClassVar[str] = ERR_INSUFFICIENT_PURGE
