"""ImpactModelRegistry (S-24.12)."""

from __future__ import annotations

from app.domain.simulation.impact_model_definition import ImpactModelDefinition
from app.exceptions.unknown_impact_model_error import UnknownImpactModelError


class ImpactModelRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, ImpactModelDefinition] = {}

    def register(self, definition: ImpactModelDefinition) -> None:
        self._definitions[definition.key] = definition

    def get(self, key: str) -> ImpactModelDefinition:
        try:
            return self._definitions[key]
        except KeyError:
            raise UnknownImpactModelError(details={"impact_model_key": key}) from None

    def all(self) -> tuple[ImpactModelDefinition, ...]:
        return tuple(self._definitions.values())


IMPACT_MODEL_REGISTRY = ImpactModelRegistry()
