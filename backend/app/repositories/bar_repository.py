"""All bar and calendar persistence: the single chokepoint every reader of
price data goes through."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import date

import pandas as pd

from app.domain.market.timeframe import Timeframe
from app.models.api.bar_coverage import BarCoverage
from app.models.api.bar_storage_row import BarStorageRow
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
    def count_bars(self, symbol: str, start_date: date, end_date: date) -> int:
        """How many bars are stored for the symbol inside the range, inclusive.
        Zero for a symbol with no row at all, because the fetch plan asks this
        of a ticker that may never have been fetched."""

    @abstractmethod
    def count_filled_bars(self, symbol: str, start_date: date, end_date: date) -> int:
        """How many of those stored bars are carried rather than fetched.
        Ingestion writes a row for every session in a fetched span, carrying
        the last real close into the ones the vendor did not supply, so
        count_bars alone cannot tell a complete window from one held together
        by invented prices. Zero for an unknown ticker, on the same rule as
        count_bars."""

    @abstractmethod
    def list_bar_storage(self, limit: int, offset: int) -> tuple[BarStorageRow, ...]:
        """How much history each symbol holds, for the Storage tab's bar
        list. Ordered by stored size, largest first, because the
        screen exists to answer what is taking the space."""

    @abstractmethod
    def count_stored_symbols(self) -> int:
        """How many symbols hold at least one bar in this timeframe."""

    @abstractmethod
    def delete_symbol_bars(self, symbol_id: int) -> int:
        """Removes every bar stored for that symbol row and answers how many
        rows went. By id rather than by ticker, because a ticker is unique
        only within an exchange and the caller has already resolved which row
        it means."""

    @abstractmethod
    def list_coverage(self, symbol_ids: Sequence[int]) -> dict[int, BarCoverage]:
        """What history each of those symbols holds, keyed by symbol id. One
        read for a whole page, so the Tickers table costs a fixed number of
        queries rather than one per row. A symbol with no bars is
        absent from the result rather than present as an empty coverage."""

    @abstractmethod
    def get_symbol_coverage(self, symbol_id: int) -> BarCoverage: ...
