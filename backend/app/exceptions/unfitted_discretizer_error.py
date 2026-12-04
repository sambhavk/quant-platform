"""A discretizer was asked to transform before it was fitted."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_DISCRETIZER_NOT_FITTED
from app.exceptions.domain_error import DomainError


class UnfittedDiscretizerError(DomainError):
    code: ClassVar[str] = ERR_DISCRETIZER_NOT_FITTED
