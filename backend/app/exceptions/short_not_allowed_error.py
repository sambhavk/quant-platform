"""A short position was requested where the strategy version or the venue forbids one."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_SHORT_NOT_ALLOWED
from app.exceptions.domain_error import DomainError


class ShortNotAllowedError(DomainError):
    code: ClassVar[str] = ERR_SHORT_NOT_ALLOWED
