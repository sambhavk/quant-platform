"""A choice names a parameter its owner does not declare."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_PARAMETER
from app.exceptions.domain_error import DomainError


class UnknownParameterError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_PARAMETER
