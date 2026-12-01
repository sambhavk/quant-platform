"""The active indicator configuration cannot be deleted; save a new version first."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INDICATOR_CONFIG_ACTIVE
from app.exceptions.domain_error import DomainError


class IndicatorConfigActiveError(DomainError):
    code: ClassVar[str] = ERR_INDICATOR_CONFIG_ACTIVE
