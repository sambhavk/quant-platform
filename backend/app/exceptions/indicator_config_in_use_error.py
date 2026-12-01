"""A strategy version is pinned to the configuration, so it cannot be deleted."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INDICATOR_CONFIG_IN_USE
from app.exceptions.domain_error import DomainError


class IndicatorConfigInUseError(DomainError):
    code: ClassVar[str] = ERR_INDICATOR_CONFIG_IN_USE
