"""The label builders that resolve return thresholds.

A Protocol rather than a method on LabelBuilder, because a reward rule such as
DailyReturnRewardBuilder has no quantile thresholds at all: putting
resolve_thresholds on the base would force every future rule to answer a
question only a quantile rule can. A caller that wants thresholds narrows to
this shape and handles "this builder exposes none" itself.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import pandas as pd

from app.models.api.label_threshold_resolution import LabelThresholdResolution


@runtime_checkable
class ThresholdResolvingLabelBuilder(Protocol):
    def cost_floor(self, impact: float) -> float: ...

    def resolve_thresholds(self, prices: pd.Series, impact: float) -> LabelThresholdResolution: ...
