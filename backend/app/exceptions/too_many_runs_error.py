"""A comparison was asked for more runs than the limit allows."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_TOO_MANY_RUNS
from app.exceptions.domain_error import DomainError


class TooManyRunsError(DomainError):
    code: ClassVar[str] = ERR_TOO_MANY_RUNS
