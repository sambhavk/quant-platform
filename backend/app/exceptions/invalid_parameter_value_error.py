"""A parameter value is outside its declared kind or bounds."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_PARAMETER_OUT_OF_RANGE
from app.exceptions.domain_error import DomainError


class InvalidParameterValueError(DomainError):
    code: ClassVar[str] = ERR_PARAMETER_OUT_OF_RANGE
