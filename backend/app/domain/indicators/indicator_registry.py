"""IndicatorRegistry (S-24.4)."""

from __future__ import annotations

from app.domain.indicators.indicator_definition import IndicatorDefinition
from app.exceptions.unknown_indicator_error import UnknownIndicatorError


class IndicatorRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, IndicatorDefinition] = {}

    def register(self, definition: IndicatorDefinition) -> None:
        self._definitions[definition.key] = definition

    def get(self, key: str) -> IndicatorDefinition:
        try:
            return self._definitions[key]
        except KeyError:
            raise UnknownIndicatorError(details={"indicator_key": key}) from None

    def all(self) -> tuple[IndicatorDefinition, ...]:
        return tuple(self._definitions.values())


INDICATOR_REGISTRY = IndicatorRegistry()
