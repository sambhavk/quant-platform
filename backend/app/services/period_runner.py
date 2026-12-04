"""Run one period of one strategy end to end.

It exists so the pipeline order — indicators, positions, trades, simulation,
metrics, benchmark — is written once. The orchestrator uses it per period and
the hyperparameter search uses it per trial, so a search scores a candidate
through exactly the pipeline a backtest would report, which is the point of
scoring on a strategy metric rather than on label error.

`prepare` is separate from `run` for the search's sake: every trial of one
search reads the same indicator frame and the same prices, so they are built
once and reused. `score` additionally skips the benchmark, which no trial's
objective reads and which would otherwise be simulated once per candidate.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from app.domain.metrics.metrics_service import MetricsService
from app.domain.metrics.performance_metrics import PerformanceMetrics
from app.domain.simulation.portfolio_simulator import PortfolioSimulator
from app.domain.simulation.sized_order_source_builder import SizedOrderSourceBuilder
from app.domain.strategies.strategy import Strategy
from app.models.api.period_inputs import PeriodInputs
from app.models.api.period_outcome import PeriodOutcome
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.models.api.simulation_result import SimulationResult
from app.models.api.strategy_version_view import StrategyVersionView
from app.repositories.bar_repository import BarRepository
from app.services.benchmark_service import BenchmarkService
from app.services.indicator_service import IndicatorService

PORTFOLIO_VALUE_COLUMN = "portfolio_value"
BENCHMARK_VALUE_COLUMN = "benchmark_value"
CASH_COLUMN = "cash"
DRAWDOWN_COLUMN = "drawdown"
BENCHMARK_TRADE_COUNT = 1


class PeriodRunner:
    def __init__(
        self,
        indicator_service: IndicatorService,
        bar_repository: BarRepository,
        order_source_builder: SizedOrderSourceBuilder,
        simulator: PortfolioSimulator,
        metrics_service: MetricsService,
        benchmark_service: BenchmarkService,
    ) -> None:
        self._indicator_service = indicator_service
        self._bar_repository = bar_repository
        self._order_source_builder = order_source_builder
        self._simulator = simulator
        self._metrics_service = metrics_service
        self._benchmark_service = benchmark_service

    def prepare(
        self,
        view: StrategyVersionView,
        start_date: date,
        end_date: date,
        indicator_specs: tuple[ResolvedIndicatorSpec, ...],
    ) -> PeriodInputs:
        frame = self._indicator_service.build_indicator_frame(
            view.symbol, start_date, end_date, indicator_specs
        )
        prices = self._bar_repository.get_close_series(view.symbol, start_date, end_date).loc[
            frame.index
        ]
        return PeriodInputs(
            start_date=start_date, end_date=end_date, indicator_frame=frame, prices=prices
        )

    def run(
        self,
        strategy: Strategy,
        view: StrategyVersionView,
        period: str,
        inputs: PeriodInputs,
        starting_capital: Decimal,
    ) -> PeriodOutcome:
        simulated = self._simulate(strategy, view, inputs, starting_capital)
        # The comparison is buy-and-hold of the symbol the strategy trades, not
        # the venue's index, and it is simulated through this run's own cost and
        # impact model so both sides of the comparison pay the same charges.
        benchmark = self._benchmark_service.simulate_benchmark(
            view.symbol, inputs.trading_dates, starting_capital, self._simulator
        )
        return PeriodOutcome(
            period=period,
            start_date=inputs.start_date,
            end_date=inputs.end_date,
            metrics=self._metrics_service.compute(
                simulated.portfolio_value, simulated.trade_count, simulated.activity
            ),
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
        inputs: PeriodInputs,
        starting_capital: Decimal,
        objective_key: str,
    ) -> float:
        """One number for one hyperparameter trial. No benchmark is simulated:
        no objective reads it, and a search would otherwise pay for the same
        buy-and-hold curve once per candidate."""
        simulated = self._simulate(strategy, view, inputs, starting_capital)
        metrics = self._metrics_service.compute(
            simulated.portfolio_value, simulated.trade_count, simulated.activity
        )
        return metrics.value_of(objective_key)

    def _simulate(
        self,
        strategy: Strategy,
        view: StrategyVersionView,
        inputs: PeriodInputs,
        starting_capital: Decimal,
    ) -> SimulationResult:
        positions = strategy.target_positions(inputs.indicator_frame, inputs.prices)
        orders = self._order_source_builder.build(view.symbol, positions)
        return self._simulator.simulate_orders(
            orders, inputs.prices.to_frame(name=view.symbol), starting_capital
        )

    def _benchmark_metrics(self, benchmark_value: pd.Series) -> PerformanceMetrics:
        """The benchmark trades once, so its trade count is not the
        strategy's. No activity is passed either: buy-and-hold is in the market
        by construction and closes nothing, so exposure, turnover and hit rate
        would be arithmetic without meaning. They come back absent instead, and
        the comparison table says so rather than printing a figure next to the
        strategy's."""
        return self._metrics_service.compute(benchmark_value, BENCHMARK_TRADE_COUNT)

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
