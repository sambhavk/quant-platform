"""A learner was queried before it was trained."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_LEARNER_NOT_TRAINED
from app.exceptions.domain_error import DomainError


class UntrainedLearnerError(DomainError):
    code: ClassVar[str] = ERR_LEARNER_NOT_TRAINED
