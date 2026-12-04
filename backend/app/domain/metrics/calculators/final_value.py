"""The portfolio value on the last measured bar."""

from __future__ import annotations

from app.constants.metrics import (
    METRIC_DESCRIPTION_FINAL_VALUE,
    METRIC_LABEL_FINAL_VALUE,
    METRIC_UNIT_CURRENCY,
)
from app.constants.simulation import METRIC_KEY_FINAL_VALUE
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext


class FinalValueCalculator(MetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_FINAL_VALUE

    @property
    def label(self) -> str:
        return METRIC_LABEL_FINAL_VALUE

    @property
    def description(self) -> str:
        return METRIC_DESCRIPTION_FINAL_VALUE

    @property
    def unit(self) -> str:
        return METRIC_UNIT_CURRENCY

    @property
    def higher_is_better(self) -> bool:
        return True

    def compute(self, context: MetricContext) -> float:
        return float(context.portfolio_value.iloc[-1])
