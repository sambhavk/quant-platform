"""A job type with no registered handler.

The S-10.2 table groups this with the registry misses rather than giving it
its own code, and an enqueue is a request, so it answers 422.
"""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_STRATEGY_KIND
from app.exceptions.domain_error import DomainError


class UnknownJobTypeError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_STRATEGY_KIND
