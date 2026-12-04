"""Annualized Sharpe ratio: the mean daily return over its standard
deviation, scaled by the annualization factor.

The annualization factor is the square root of the exchange's session count,
and a zero standard deviation reports ZERO_VOLATILITY_SHARPE_RATIO instead of
dividing by zero.
"""

from __future__ import annotations

import math

from app.constants.metrics import (
    METRIC_DESCRIPTION_SHARPE_RATIO,
    METRIC_LABEL_SHARPE_RATIO,
    METRIC_UNIT_RATIO,
    ZERO_VOLATILITY_SHARPE_RATIO,
)
from app.constants.simulation import METRIC_KEY_SHARPE_RATIO
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext


class SharpeRatioCalculator(MetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_SHARPE_RATIO

    @property
    def label(self) -> str:
        return METRIC_LABEL_SHARPE_RATIO

    @property
    def description(self) -> str:
        return METRIC_DESCRIPTION_SHARPE_RATIO

    @property
    def unit(self) -> str:
        return METRIC_UNIT_RATIO

    @property
    def higher_is_better(self) -> bool:
        return True

    def compute(self, context: MetricContext) -> float:
        daily_returns = context.daily_returns
        std_daily_return = float(daily_returns.std())
        if std_daily_return == 0.0:
            return ZERO_VOLATILITY_SHARPE_RATIO
        excess_daily_return = float(daily_returns.mean()) - context.risk_free_rate
        annualization = math.sqrt(context.trading_days_per_year)
        return annualization * excess_daily_return / std_daily_return
