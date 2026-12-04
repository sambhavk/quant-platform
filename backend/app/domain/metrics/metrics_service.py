"""The standard metric block of one measured run.

This service names no metric: it builds the context once and runs whatever
the registry holds, which is why a new metric reaches the reported block
without an edit here.

A calculator that cannot measure the series it was given - exposure on the
benchmark curve, a hit rate over no closed trips - is left out of the block
rather than reported as zero, so an absent metric reads as absent all the way
to the API.
"""

from __future__ import annotations

import pandas as pd

from app.constants.simulation import MINIMUM_METRIC_BARS, RISK_FREE_RATE
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.metrics.metric_context import MetricContext
from app.domain.metrics.metric_registry import MetricRegistry
from app.domain.metrics.performance_metrics import PerformanceMetrics
from app.domain.simulation.simulation_activity import SimulationActivity
from app.exceptions.insufficient_series_length_error import InsufficientSeriesLengthError

FIRST_RETURN_ROW = 1


class MetricsService:
    def __init__(
        self,
        registry: MetricRegistry,
        exchange: ExchangeAdapter,
        risk_free_rate: float = RISK_FREE_RATE,
    ) -> None:
        self._registry = registry
        self._exchange = exchange
        self._risk_free_rate = risk_free_rate

    def compute(
        self,
        portfolio_value: pd.Series,
        trade_count: int,
        activity: SimulationActivity | None = None,
    ) -> PerformanceMetrics:
        self._require_measurable_length(portfolio_value)
        context = MetricContext(
            portfolio_value=portfolio_value,
            daily_returns=self._daily_returns(portfolio_value),
            trade_count=trade_count,
            trading_days_per_year=self._exchange.trading_days_per_year,
            risk_free_rate=self._risk_free_rate,
            activity=activity,
        )
        return PerformanceMetrics(
            values={
                calculator.key: calculator.compute(context)
                for calculator in self._registry.all()
                if calculator.can_compute(context)
            }
        )

    def compute_drawdown_series(self, portfolio_value: pd.Series) -> pd.Series:
        self._require_measurable_length(portfolio_value)
        return portfolio_value / portfolio_value.cummax() - 1

    def _daily_returns(self, portfolio_value: pd.Series) -> pd.Series:
        """The first row is dropped, not zeroed: a zero first return would
        pull the mean and the standard deviation toward zero and so change
        every Sharpe ratio."""
        return (portfolio_value / portfolio_value.shift(FIRST_RETURN_ROW) - 1).iloc[
            FIRST_RETURN_ROW:
        ]

    def _require_measurable_length(self, portfolio_value: pd.Series) -> None:
        bar_count = len(portfolio_value)
        if bar_count < MINIMUM_METRIC_BARS:
            raise InsufficientSeriesLengthError(
                details={"bar_count": bar_count, "minimum_bar_count": MINIMUM_METRIC_BARS}
            )
