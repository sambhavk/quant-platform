"""The calendar cannot supply the warmup bars the indicators need."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INSUFFICIENT_WARMUP
from app.exceptions.domain_error import DomainError


class InsufficientWarmupError(DomainError):
    code: ClassVar[str] = ERR_INSUFFICIENT_WARMUP
