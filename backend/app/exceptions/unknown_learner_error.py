"""A learner key has no registered definition."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_UNKNOWN_LEARNER
from app.exceptions.domain_error import DomainError


class UnknownLearnerError(DomainError):
    code: ClassVar[str] = ERR_UNKNOWN_LEARNER
