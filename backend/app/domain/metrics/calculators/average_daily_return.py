"""Mean of the daily returns, whose first row is dropped rather than
zeroed."""

from __future__ import annotations

from app.constants.metrics import (
    METRIC_DESCRIPTION_AVERAGE_DAILY_RETURN,
    METRIC_LABEL_AVERAGE_DAILY_RETURN,
    METRIC_UNIT_PERCENT,
)
from app.constants.simulation import METRIC_KEY_AVERAGE_DAILY_RETURN
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext


class AverageDailyReturnCalculator(MetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_AVERAGE_DAILY_RETURN

    @property
    def label(self) -> str:
        return METRIC_LABEL_AVERAGE_DAILY_RETURN

    @property
    def description(self) -> str:
        return METRIC_DESCRIPTION_AVERAGE_DAILY_RETURN

    @property
    def unit(self) -> str:
        return METRIC_UNIT_PERCENT

    @property
    def higher_is_better(self) -> bool:
        return True

    def compute(self, context: MetricContext) -> float:
        return float(context.daily_returns.mean())
