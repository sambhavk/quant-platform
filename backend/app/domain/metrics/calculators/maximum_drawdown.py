"""Deepest peak-to-trough decline, as a negative fraction. The ML4T
investor_report loop is expressed as the vectorized cummax form (S-25.4)."""

from __future__ import annotations

from app.constants.metrics import METRIC_LABEL_MAXIMUM_DRAWDOWN
from app.constants.simulation import METRIC_KEY_MAXIMUM_DRAWDOWN
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext


class MaximumDrawdownCalculator(MetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_MAXIMUM_DRAWDOWN

    @property
    def label(self) -> str:
        return METRIC_LABEL_MAXIMUM_DRAWDOWN

    @property
    def higher_is_better(self) -> bool:
        return True

    def compute(self, context: MetricContext) -> float:
        values = context.portfolio_value
        return float((values / values.cummax() - 1).min())
