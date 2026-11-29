"""The single call site that populates LabelBuilderRegistry (S-24.6)."""

from __future__ import annotations

from app.domain.labeling.daily_return_reward_builder import DailyReturnRewardBuilder
from app.domain.labeling.forward_return_label_builder import ForwardReturnLabelBuilder
from app.domain.labeling.label_builder_registry import LabelBuilderRegistry


def register_builtin_label_builders(registry: LabelBuilderRegistry) -> None:
    registry.register(ForwardReturnLabelBuilder())
    registry.register(DailyReturnRewardBuilder())
