"""A state index falls outside the learner's state space."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_STATE_OUT_OF_RANGE
from app.exceptions.domain_error import DomainError


class InvalidStateIndexError(DomainError):
    code: ClassVar[str] = ERR_STATE_OUT_OF_RANGE
