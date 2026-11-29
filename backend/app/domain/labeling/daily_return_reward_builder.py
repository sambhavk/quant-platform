"""Per-bar rewards for the reinforcement family (S-6.7).

A Q-learner is not told which position was right; it is told what holding a
long would have paid on that bar, one bar after the signal, and it learns the
policy from that.
"""

from __future__ import annotations

import pandas as pd

from app.constants.labeling import (
    LABEL_BUILDER_KEY_DAILY_RETURN_REWARD,
    LABEL_KIND_REWARD,
    REWARD_THRESHOLD,
)
from app.constants.simulation import EXECUTION_DELAY_DAYS
from app.domain.indicators.parameter_spec import ParameterSpec
from app.domain.labeling.label_builder import LabelBuilder
from app.exceptions.degenerate_label_error import DegenerateLabelError
from app.models.api.label_result import LabelResult


class DailyReturnRewardBuilder(LabelBuilder):
    def __init__(self, execution_delay_days: int = EXECUTION_DELAY_DAYS) -> None:
        self._execution_delay_days = execution_delay_days

    @property
    def key(self) -> str:
        return LABEL_BUILDER_KEY_DAILY_RETURN_REWARD

    @property
    def label_kind(self) -> str:
        return LABEL_KIND_REWARD

    @property
    def parameters(self) -> tuple[ParameterSpec, ...]:
        return ()

    def build(self, prices: pd.Series, impact: float) -> LabelResult:
        del impact  # a reward is a price move; costs are charged by the simulator
        delayed = prices.shift(-self._execution_delay_days)
        rewards = (delayed.shift(-1) / delayed - 1).dropna()
        if rewards.empty:
            raise DegenerateLabelError(details={"usable_rows": 0, "reason": "no_reward_rows"})
        return LabelResult(
            labels=rewards,
            buy_threshold=REWARD_THRESHOLD,
            sell_threshold=REWARD_THRESHOLD,
            dropped_rows=len(prices) - len(rewards),
        )
