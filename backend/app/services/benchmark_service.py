"""The buy-and-hold comparison every run is measured against.

The benchmark instrument is the symbol the strategy itself trades, so the
comparison answers "would simply holding this stock have done better" rather
than measuring a single-stock strategy against the venue's index. The symbol is
passed in per call: it is run-scoped identity, and this service is built once
per run by a factory that has no strategy of its own.

A missing benchmark is a hard failure: a run with no comparison is not a
complete result.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from app.constants.errors import (
    BENCHMARK_REASON_NO_PRIOR_CLOSE,
    DETAIL_KEY_MISSING_SESSIONS,
    DETAIL_KEY_REASON,
    DETAIL_KEY_SYMBOL,
)
from app.domain.simulation.benchmark_policy import BenchmarkPolicy
from app.domain.simulation.portfolio_simulator import PortfolioSimulator
from app.exceptions.missing_bar_data_error import MissingBarDataError
from app.models.api.simulation_result import SimulationResult
from app.repositories.bar_repository import BarRepository
from app.services.bar_coverage import BarCoverage

FIRST_BAR = 0
LAST_BAR = -1


class BenchmarkService:
    def __init__(
        self,
        bar_repository: BarRepository,
        policy: BenchmarkPolicy,
        bar_coverage: BarCoverage,
    ) -> None:
        self._bar_repository = bar_repository
        self._policy = policy
        self._bar_coverage = bar_coverage

    def build_benchmark_trades(
        self, benchmark_symbol: str, trading_dates: list[date], starting_capital: Decimal
    ) -> pd.DataFrame:
        prices = self._load_benchmark_prices(benchmark_symbol, trading_dates)
        return self._policy.build_trades(benchmark_symbol, trading_dates, prices, starting_capital)

    def simulate_benchmark(
        self,
        benchmark_symbol: str,
        trading_dates: list[date],
        starting_capital: Decimal,
        simulator: PortfolioSimulator,
    ) -> SimulationResult:
        prices = self._load_benchmark_prices(benchmark_symbol, trading_dates)
        trades = self._policy.build_trades(
            benchmark_symbol, trading_dates, prices, starting_capital
        )
        return simulator.simulate(trades, prices.to_frame(name=benchmark_symbol), starting_capital)

    def _load_benchmark_prices(self, benchmark_symbol: str, trading_dates: list[date]) -> pd.Series:
        """Reindexed onto the run's own trading dates, so the benchmark is
        valued on exactly the bars the strategy was.

        Forward-filled only. A session with no close on or before it cannot be
        priced from anything the run is allowed to know, and filling it
        backward from a later close would start the comparison with a price
        from the future - which flatters or punishes the strategy for free.
        Such a run is refused instead, consistent with a missing benchmark
        being a hard failure.
        """
        if not trading_dates:
            raise MissingBarDataError(
                details={DETAIL_KEY_SYMBOL: benchmark_symbol, "trading_days": 0}
            )
        # The benchmark is an ordinary symbol, and the run that needs it may be
        # the first thing to ask for this span, so its history is grown the same
        # way a strategy's is rather than failing the run.
        self._bar_coverage.ensure_covered(
            benchmark_symbol, trading_dates[FIRST_BAR], trading_dates[LAST_BAR]
        )
        closes = self._bar_repository.get_close_series(
            benchmark_symbol, trading_dates[FIRST_BAR], trading_dates[LAST_BAR]
        )
        prices = closes.reindex(pd.DatetimeIndex(trading_dates)).ffill()
        unpriced = int(prices.isna().sum())
        if unpriced:
            raise MissingBarDataError(
                details={
                    DETAIL_KEY_SYMBOL: benchmark_symbol,
                    "start_date": trading_dates[FIRST_BAR].isoformat(),
                    "end_date": trading_dates[LAST_BAR].isoformat(),
                    DETAIL_KEY_REASON: BENCHMARK_REASON_NO_PRIOR_CLOSE,
                    DETAIL_KEY_MISSING_SESSIONS: unpriced,
                }
            )
        return prices
