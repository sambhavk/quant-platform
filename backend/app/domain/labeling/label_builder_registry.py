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


LABEL_BUILDER_REGISTRY = LabelBuilderRegistry()
