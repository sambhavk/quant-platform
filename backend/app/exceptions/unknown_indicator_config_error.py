"""No indicator configuration matches that identifier."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_INDICATOR_CONFIG
from app.exceptions.domain_error import DomainError


class UnknownIndicatorConfigError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_INDICATOR_CONFIG
