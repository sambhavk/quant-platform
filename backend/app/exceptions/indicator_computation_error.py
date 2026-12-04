"""A null survived into the evaluation slice."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_INDICATOR_NAN
from app.exceptions.domain_error import DomainError


class IndicatorComputationError(DomainError):
    code: ClassVar[str] = ERR_INDICATOR_NAN
