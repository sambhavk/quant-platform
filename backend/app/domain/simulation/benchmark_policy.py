"""How the comparison portfolio is traded (S-6.15).

Adapted from the ML4T p8 build_benchmark_trades (S-25.4): the day-0 shape is
kept, the fixed 1000 shares become a PositionSizer call and the instrument
becomes the exchange's benchmark symbol rather than the traded one.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal

import pandas as pd


class BenchmarkPolicy(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @abstractmethod
    def build_trades(
        self,
        symbol: str,
        trading_dates: list[date],
        prices: pd.Series,
        starting_capital: Decimal,
    ) -> pd.DataFrame: ...
