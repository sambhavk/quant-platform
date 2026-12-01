"""The NIFTY 50 buy-and-hold comparison every run is measured against
(S-6.15, R-11).

The benchmark instrument comes from the exchange adapter, so the comparison is
the venue's index rather than ML4T's "buy 1000 shares of the traded symbol".
A missing benchmark is a hard failure: a run with no comparison does not
satisfy R-11.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from app.domain.exchanges.exchange_adapter import ExchangeAdapter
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
        exchange: ExchangeAdapter,
        bar_coverage: BarCoverage,
    ) -> None:
        self._bar_repository = bar_repository
        self._policy = policy
        self._exchange = exchange
        self._bar_coverage = bar_coverage

    def build_benchmark_trades(
        self, trading_dates: list[date], starting_capital: Decimal
    ) -> pd.DataFrame:
        symbol = self._exchange.benchmark_symbol
        prices = self._load_benchmark_prices(trading_dates)
        return self._policy.build_trades(symbol, trading_dates, prices, starting_capital)

    def simulate_benchmark(
        self,
        trading_dates: list[date],
        starting_capital: Decimal,
        simulator: PortfolioSimulator,
    ) -> SimulationResult:
        symbol = self._exchange.benchmark_symbol
        prices = self._load_benchmark_prices(trading_dates)
        trades = self._policy.build_trades(symbol, trading_dates, prices, starting_capital)
        return simulator.simulate(trades, prices.to_frame(name=symbol), starting_capital)

    def _load_benchmark_prices(self, trading_dates: list[date]) -> pd.Series:
        """Reindexed onto the run's own trading dates, so the benchmark is
        valued on exactly the bars the strategy was."""
        symbol = self._exchange.benchmark_symbol
        if not trading_dates:
            raise MissingBarDataError(details={"symbol": symbol, "trading_days": 0})
        # The benchmark is an ordinary symbol, and the run that needs it may be
        # the first thing to ask for this span, so its history is grown the same
        # way a strategy's is rather than failing the run.
        self._bar_coverage.ensure_covered(symbol, trading_dates[FIRST_BAR], trading_dates[LAST_BAR])
        closes = self._bar_repository.get_close_series(
            symbol, trading_dates[FIRST_BAR], trading_dates[LAST_BAR]
        )
        prices = closes.reindex(pd.DatetimeIndex(trading_dates)).ffill().bfill()
        if prices.isna().any():
            raise MissingBarDataError(
                details={
                    "symbol": symbol,
                    "start_date": trading_dates[FIRST_BAR].isoformat(),
                    "end_date": trading_dates[LAST_BAR].isoformat(),
                }
            )
        return prices
