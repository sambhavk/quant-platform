"""LabelBuilderRegistry (S-24.6). A triple-barrier or volatility-scaled rule
is one new file plus one registration line."""

from __future__ import annotations

from app.domain.labeling.label_builder import LabelBuilder
from app.exceptions.unknown_label_builder_error import UnknownLabelBuilderError


class LabelBuilderRegistry:
    def __init__(self) -> None:
        self._builders: dict[str, LabelBuilder] = {}

    def register(self, builder: LabelBuilder) -> None:
        self._builders[builder.key] = builder

    def get(self, key: str) -> LabelBuilder:
        try:
            return self._builders[key]
        except KeyError:
            raise UnknownLabelBuilderError(details={"label_builder_key": key}) from None

    def all(self) -> tuple[LabelBuilder, ...]:
        return tuple(self._builders.values())

    def build(self, key: str, parameters: dict[str, object]) -> LabelBuilder:
        """A registered member is a prototype carrying its defaults; a strategy
        version's own resolved parameters make a new one of the same type. This
        keeps one registry rather than a second key-to-class map that could
        drift from it."""
        prototype = self.get(key)
        return type(prototype)(**parameters)


LABEL_BUILDER_REGISTRY = LabelBuilderRegistry()
