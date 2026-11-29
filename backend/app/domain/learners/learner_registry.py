"""LearnerRegistry (S-6.6.7). A key is only ever a dictionary lookup: it is
never interpolated into a module path, an import, a file path or SQL, which is
why an unknown key is a rejected request rather than an import error (S-14)."""

from __future__ import annotations

from app.domain.learners.learner_definition import LearnerDefinition
from app.exceptions.unknown_learner_error import UnknownLearnerError


class LearnerRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, LearnerDefinition] = {}

    def register(self, definition: LearnerDefinition) -> None:
        self._definitions[definition.key] = definition

    def get(self, key: str) -> LearnerDefinition:
        try:
            return self._definitions[key]
        except KeyError:
            raise UnknownLearnerError(details={"learner_key": key}) from None

    def all(self) -> tuple[LearnerDefinition, ...]:
        return tuple(self._definitions.values())


LEARNER_REGISTRY = LearnerRegistry()
