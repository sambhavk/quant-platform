"""A metric key has no registered calculator."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_METRIC
from app.exceptions.domain_error import DomainError


class UnknownMetricError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_METRIC
