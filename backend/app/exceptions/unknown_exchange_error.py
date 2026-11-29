"""An exchange key has no registered adapter."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_EXCHANGE
from app.exceptions.domain_error import DomainError


class UnknownExchangeError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_EXCHANGE
