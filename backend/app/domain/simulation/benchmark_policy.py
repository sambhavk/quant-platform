"""How the comparison portfolio is traded.

The whole position is taken on day 0 and then left alone. How many shares
that is comes from a PositionSizer call, and the instrument traded is the
exchange's benchmark symbol rather than the strategy's own.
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
