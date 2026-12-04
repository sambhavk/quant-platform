"""A training action against a strategy that has nothing to train."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_TRAINING_NOT_APPLICABLE
from app.exceptions.domain_error import DomainError


class TrainingNotApplicableError(DomainError):
    code: ClassVar[str] = ERR_TRAINING_NOT_APPLICABLE
