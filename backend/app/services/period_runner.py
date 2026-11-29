"""Run one period of one strategy end to end (S-6.16 step 2).

It exists so the pipeline order — indicators, positions, trades, simulation,
metrics, benchmark — is written once. The orchestrator uses it per period and
the hyperparameter search uses it per trial, so a search scores a candidate
through exactly the pipeline a backtest would report, which is the whole point
of scoring on a strategy metric rather than on label error (A-9).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from app.domain.metrics.metrics_service import MetricsService
from app.domain.metrics.performance_metrics import PerformanceMetrics
from app.domain.simulation.portfolio_simulator import PortfolioSimulator
from app.domain.simulation.trade_builder import TradeBuilder
from app.domain.strategies.strategy import Strategy
from app.models.api.period_outcome import PeriodOutcome
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.models.api.strategy_version_view import StrategyVersionView
from app.repositories.bar_repository import BarRepository
from app.services.benchmark_service import BenchmarkService
from app.services.indicator_service import IndicatorService

PORTFOLIO_VALUE_COLUMN = "portfolio_value"
BENCHMARK_VALUE_COLUMN = "benchmark_value"
CASH_COLUMN = "cash"
DRAWDOWN_COLUMN = "drawdown"


class PeriodRunner:
    def __init__(
        self,
        indicator_service: IndicatorService,
        bar_repository: BarRepository,
        trade_builder: TradeBuilder,
        simulator: PortfolioSimulator,
        metrics_service: MetricsService,
        benchmark_service: BenchmarkService,
    ) -> None:
        self._indicator_service = indicator_service
        self._bar_repository = bar_repository
        self._trade_builder = trade_builder
        self._simulator = simulator
        self._metrics_service = metrics_service
        self._benchmark_service = benchmark_service

    def run(
        self,
        strategy: Strategy,
        view: StrategyVersionView,
        period: str,
        start_date: date,
        end_date: date,
        starting_capital: Decimal,
        indicator_specs: tuple[ResolvedIndicatorSpec, ...],
    ) -> PeriodOutcome:
        frame = self._indicator_service.build_indicator_frame(
            view.symbol, start_date, end_date, indicator_specs
        )
        prices = self._bar_repository.get_close_series(view.symbol, start_date, end_date).loc[
            frame.index
        ]
        positions = strategy.target_positions(frame, prices)
        trades = self._trade_builder.build(view.symbol, positions, prices, starting_capital)
        price_frame = prices.to_frame(name=view.symbol)
        simulated = self._simulator.simulate(trades, price_frame, starting_capital)

        trading_dates = [timestamp.date() for timestamp in prices.index]
        benchmark = self._benchmark_service.simulate_benchmark(
            trading_dates, starting_capital, self._simulator
        )
        return PeriodOutcome(
            period=period,
            start_date=start_date,
            end_date=end_date,
            metrics=self._metrics_service.compute(simulated.portfolio_value, simulated.trade_count),
            benchmark_metrics=self._benchmark_metrics(benchmark.portfolio_value),
            equity=self._equity_frame(
                simulated.portfolio_value, benchmark.portfolio_value, simulated.cash
            ),
            trades=simulated.trade_log,
            trade_count=simulated.trade_count,
            total_cost=simulated.total_cost,
        )

    def score(
        self,
        strategy: Strategy,
        view: StrategyVersionView,
        period: str,
        start_date: date,
        end_date: date,
        starting_capital: Decimal,
        indicator_specs: tuple[ResolvedIndicatorSpec, ...],
        objective_key: str,
    ) -> float:
        """One number for a hyperparameter trial: the same pipeline, read
        through one metric."""
        outcome = self.run(
            strategy,
            view,
            period,
            start_date,
            end_date,
            starting_capital,
            indicator_specs,
        )
        return outcome.metrics.value_of(objective_key)

    def _benchmark_metrics(self, benchmark_value: pd.Series) -> PerformanceMetrics:
        """The benchmark trades once, so its trade count is not the
        strategy's."""
        return self._metrics_service.compute(benchmark_value, trade_count=1)

    def _equity_frame(
        self, portfolio_value: pd.Series, benchmark_value: pd.Series, cash: pd.Series
    ) -> pd.DataFrame:
        aligned_benchmark = benchmark_value.reindex(portfolio_value.index).ffill()
        return pd.DataFrame(
            {
                PORTFOLIO_VALUE_COLUMN: portfolio_value,
                BENCHMARK_VALUE_COLUMN: aligned_benchmark,
                CASH_COLUMN: cash,
                DRAWDOWN_COLUMN: self._metrics_service.compute_drawdown_series(portfolio_value),
            }
        )
