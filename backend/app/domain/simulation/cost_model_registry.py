"""CostModelRegistry (S-24.12). A venue's cost model, an intraday variant or a
broker's slab is one new file plus one registration line."""

from __future__ import annotations

from app.domain.simulation.cost_model_definition import CostModelDefinition
from app.exceptions.unknown_cost_model_error import UnknownCostModelError


class CostModelRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, CostModelDefinition] = {}

    def register(self, definition: CostModelDefinition) -> None:
        self._definitions[definition.key] = definition

    def get(self, key: str) -> CostModelDefinition:
        try:
            return self._definitions[key]
        except KeyError:
            raise UnknownCostModelError(details={"cost_model_key": key}) from None

    def all(self) -> tuple[CostModelDefinition, ...]:
        return tuple(self._definitions.values())

    def for_exchange(self, exchange_key: str) -> tuple[CostModelDefinition, ...]:
        return tuple(
            definition
            for definition in self._definitions.values()
            if exchange_key in definition.exchange_keys
        )


COST_MODEL_REGISTRY = CostModelRegistry()
