"""StrategyKindRegistry (S-24.11). A new kind also needs one value added to
the strategies.kind CHECK in a migration, which is the one place a new member
does need one: `kind` is a closed design domain, not a plugin key."""

from __future__ import annotations

from app.domain.strategies.strategy_kind_definition import StrategyKindDefinition
from app.exceptions.unknown_strategy_kind_error import UnknownStrategyKindError


class StrategyKindRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, StrategyKindDefinition] = {}

    def register(self, definition: StrategyKindDefinition) -> None:
        self._definitions[definition.key] = definition

    def get(self, key: str) -> StrategyKindDefinition:
        try:
            return self._definitions[key]
        except KeyError:
            raise UnknownStrategyKindError(details={"kind": key}) from None

    def all(self) -> tuple[StrategyKindDefinition, ...]:
        return tuple(self._definitions.values())


STRATEGY_KIND_REGISTRY = StrategyKindRegistry()
