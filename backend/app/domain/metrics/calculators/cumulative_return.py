"""Total growth over the measured window: the last portfolio value over the
first, minus one."""

from __future__ import annotations

from app.constants.metrics import (
    METRIC_DESCRIPTION_CUMULATIVE_RETURN,
    METRIC_LABEL_CUMULATIVE_RETURN,
    METRIC_UNIT_PERCENT,
)
from app.constants.simulation import METRIC_KEY_CUMULATIVE_RETURN
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext


class CumulativeReturnCalculator(MetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_CUMULATIVE_RETURN

    @property
    def label(self) -> str:
        return METRIC_LABEL_CUMULATIVE_RETURN

    @property
    def description(self) -> str:
        return METRIC_DESCRIPTION_CUMULATIVE_RETURN

    @property
    def unit(self) -> str:
        return METRIC_UNIT_PERCENT

    @property
    def higher_is_better(self) -> bool:
        return True

    def compute(self, context: MetricContext) -> float:
        values = context.portfolio_value
        return float(values.iloc[-1] / values.iloc[0] - 1)
