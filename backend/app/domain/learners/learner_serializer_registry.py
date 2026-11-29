"""LearnerSerializerRegistry (S-6.17, S-24.5). A learner family registered
without a serializer cannot be persisted, and that gap surfaces as
ERR_LEARNER_SERIALIZER_MISSING rather than as an untyped state dictionary."""

from __future__ import annotations

from typing import Any

from app.domain.learners.learner_serializer import LearnerSerializer
from app.exceptions.learner_serializer_missing_error import LearnerSerializerMissingError


class LearnerSerializerRegistry:
    def __init__(self) -> None:
        self._serializers: dict[str, LearnerSerializer[Any]] = {}

    def register(self, serializer: LearnerSerializer[Any]) -> None:
        self._serializers[serializer.learner_key] = serializer

    def get(self, learner_key: str) -> LearnerSerializer[Any]:
        try:
            return self._serializers[learner_key]
        except KeyError:
            raise LearnerSerializerMissingError(details={"learner_key": learner_key}) from None

    def all(self) -> tuple[LearnerSerializer[Any], ...]:
        return tuple(self._serializers.values())


LEARNER_SERIALIZER_REGISTRY = LearnerSerializerRegistry()
