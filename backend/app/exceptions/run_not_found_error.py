"""A backtest run identifier resolves to no row."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_RUN_NOT_FOUND
from app.exceptions.domain_error import DomainError


class RunNotFoundError(DomainError):
    code: ClassVar[str] = ERR_RUN_NOT_FOUND
