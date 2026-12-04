"""A period whose end is not after its start."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_PERIOD_INVERTED
from app.exceptions.domain_error import DomainError


class InvertedPeriodError(DomainError):
    code: ClassVar[str] = ERR_PERIOD_INVERTED
