"""Buy the benchmark on the first trading date and never trade again
(S-6.15)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from app.constants.simulation import BENCHMARK_POLICY_KEY_BUY_AND_HOLD
from app.domain.simulation.benchmark_policy import BenchmarkPolicy
from app.domain.simulation.position_sizer import PositionSizer
from app.exceptions.missing_bar_data_error import MissingBarDataError

LONG_POSITION = 1
NO_TRADE = 0
FIRST_BAR = 0


class BuyAndHoldBenchmarkPolicy(BenchmarkPolicy):
    """How much of the capital is committed is the sizer's decision, not this
    policy's: FixedCapitalFractionSizer(BENCHMARK_CAPITAL_FRACTION) is what
    reserves the room for the buy-side charges. Holding a second fraction here
    applied it twice."""

    def __init__(self, sizer: PositionSizer) -> None:
        self._sizer = sizer

    @property
    def key(self) -> str:
        return BENCHMARK_POLICY_KEY_BUY_AND_HOLD

    def build_trades(
        self,
        symbol: str,
        trading_dates: list[date],
        prices: pd.Series,
        starting_capital: Decimal,
    ) -> pd.DataFrame:
        if not trading_dates:
            raise MissingBarDataError(details={"symbol": symbol, "trading_days": 0})
        trades = pd.DataFrame(
            NO_TRADE, index=pd.DatetimeIndex(trading_dates), columns=[symbol], dtype=int
        )
        first_bar = pd.Timestamp(trading_dates[FIRST_BAR])
        shares = self._sizer.shares_for_position(
            LONG_POSITION, float(prices.loc[first_bar]), starting_capital
        )
        trades.loc[first_bar, symbol] = shares
        return trades
