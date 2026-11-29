"""All bar and calendar persistence: the single data chokepoint that replaces
ML4T's util.get_data (S-6.4)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import pandas as pd

from app.domain.market.timeframe import Timeframe
from app.models.api.bar_coverage import BarCoverage
from app.models.api.bar_upsert_result import BarUpsertResult


class BarRepository(ABC):
    @property
    @abstractmethod
    def timeframe(self) -> Timeframe: ...

    @abstractmethod
    def upsert_bars(self, symbol_id: int, bars: pd.DataFrame) -> BarUpsertResult: ...

    @abstractmethod
    def get_close_series(self, symbol: str, start_date: date, end_date: date) -> pd.Series:
        """Named after the symbol, indexed by trading day, float64, forward-
        then-backward filled. Raises MissingBarDataError when the symbol has no
        row inside the range."""

    @abstractmethod
    def get_bar_frame(
        self, symbol: str, start_date: date, end_date: date, columns: tuple[str, ...]
    ) -> pd.DataFrame: ...

    @abstractmethod
    def insert_trading_days(self, trade_dates: list[date]) -> int: ...

    @abstractmethod
    def get_trading_days(self, start_date: date, end_date: date) -> list[date]: ...

    @abstractmethod
    def get_symbol_coverage(self, symbol_id: int) -> BarCoverage: ...
