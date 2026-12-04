"""A learner family has no registered serializer."""

from __future__ import annotations

from typing import ClassVar

from app.constants.errors import ERR_LEARNER_SERIALIZER_MISSING
from app.exceptions.domain_error import DomainError


class LearnerSerializerMissingError(DomainError):
    code: ClassVar[str] = ERR_LEARNER_SERIALIZER_MISSING
