"""That indicator configuration belongs to a different indicator."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INDICATOR_CONFIG_MISMATCH
from app.exceptions.domain_error import DomainError


class IndicatorConfigMismatchError(DomainError):
    code: ClassVar[str] = ERR_INDICATOR_CONFIG_MISMATCH
