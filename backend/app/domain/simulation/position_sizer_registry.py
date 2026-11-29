"""PositionSizerRegistry (S-24.14), served by GET /api/catalog/position-sizers."""

from __future__ import annotations

from app.domain.simulation.position_sizer_definition import PositionSizerDefinition
from app.exceptions.unknown_position_sizer_error import UnknownPositionSizerError


class PositionSizerRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, PositionSizerDefinition] = {}

    def register(self, definition: PositionSizerDefinition) -> None:
        self._definitions[definition.key] = definition

    def get(self, key: str) -> PositionSizerDefinition:
        try:
            return self._definitions[key]
        except KeyError:
            raise UnknownPositionSizerError(details={"position_sizer_key": key}) from None

    def all(self) -> tuple[PositionSizerDefinition, ...]:
        return tuple(self._definitions.values())


POSITION_SIZER_REGISTRY = PositionSizerRegistry()
