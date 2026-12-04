"""How many trades the simulated run placed. Fewer is better at an equal
return, because every trade pays costs."""

from __future__ import annotations

from app.constants.metrics import (
    METRIC_DESCRIPTION_TRADE_COUNT,
    METRIC_KEY_TRADE_COUNT,
    METRIC_LABEL_TRADE_COUNT,
    METRIC_UNIT_COUNT,
)
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext


class TradeCountCalculator(MetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_TRADE_COUNT

    @property
    def label(self) -> str:
        return METRIC_LABEL_TRADE_COUNT

    @property
    def description(self) -> str:
        return METRIC_DESCRIPTION_TRADE_COUNT

    @property
    def unit(self) -> str:
        return METRIC_UNIT_COUNT

    @property
    def higher_is_better(self) -> bool:
        return False

    def compute(self, context: MetricContext) -> float:
        return float(context.trade_count)
