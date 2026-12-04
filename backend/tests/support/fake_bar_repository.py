"""An in-memory BarRepository for unit cases whose subject is a service rule
rather than a query. Integration cases use the real Postgres repository, never
this."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import pandas as pd

from app.domain.market.timeframe import Timeframe
from app.exceptions.missing_bar_data_error import MissingBarDataError
from app.models.api.bar_coverage import BarCoverage
from app.models.api.bar_storage_row import BarStorageRow
from app.models.api.bar_upsert_result import BarUpsertResult
from app.repositories.bar_repository import BarRepository


class FakeBarRepository(BarRepository):
    def __init__(self, trading_days: list[date] | None = None) -> None:
        self._trading_days: list[date] = sorted(trading_days or [])
        self.frames: dict[str, pd.DataFrame] = {}
        self.upserts: list[tuple[int, pd.DataFrame]] = []
        # Which sessions the fake holds bars for, independent of the
        # calendar: a fetch plan's whole job is telling the two apart.
        self.bar_dates: list[date] = []
        # Which of those bars are carried rather than fetched. A separate list
        # rather than a flag per bar, because a case states the carried
        # sessions and nothing else about them.
        self.filled_bar_dates: list[date] = []

    @property
    def timeframe(self) -> Timeframe:
        return Timeframe.DAILY

    def upsert_bars(self, symbol_id: int, bars: pd.DataFrame) -> BarUpsertResult:
        self.upserts.append((symbol_id, bars))
        return BarUpsertResult(bars_inserted=len(bars), bars_updated=0)

    def get_close_series(self, symbol: str, start_date: date, end_date: date) -> pd.Series:
        return self.get_bar_frame(symbol, start_date, end_date, ("close",))["close"]

    def get_bar_frame(
        self, symbol: str, start_date: date, end_date: date, columns: tuple[str, ...]
    ) -> pd.DataFrame:
        if symbol not in self.frames:
            raise MissingBarDataError(details={"symbol": symbol})
        frame = self.frames[symbol]
        mask = (frame.index >= pd.Timestamp(start_date)) & (frame.index <= pd.Timestamp(end_date))
        return frame.loc[mask, list(columns)]

    def insert_trading_days(self, trade_dates: list[date]) -> int:
        new = [trade_date for trade_date in trade_dates if trade_date not in self._trading_days]
        self._trading_days = sorted(self._trading_days + new)
        return len(new)

    def get_trading_days(self, start_date: date, end_date: date) -> list[date]:
        return [day for day in self._trading_days if start_date <= day <= end_date]

    def count_bars(self, symbol: str, start_date: date, end_date: date) -> int:
        del symbol
        return len([day for day in self.bar_dates if start_date <= day <= end_date])

    def count_filled_bars(self, symbol: str, start_date: date, end_date: date) -> int:
        del symbol
        return len([day for day in self.filled_bar_dates if start_date <= day <= end_date])

    def list_bar_storage(self, limit: int, offset: int) -> tuple[BarStorageRow, ...]:
        """Empty: the unit cases that use this fake are about service rules,
        and storage accounting is a query the real repository answers."""
        del limit, offset
        return ()

    def count_stored_symbols(self) -> int:
        return 0

    def delete_symbol_bars(self, symbol_id: int) -> int:
        del symbol_id
        return 0

    def list_coverage(self, symbol_ids: Sequence[int]) -> dict[int, BarCoverage]:
        """Every id gets the one calendar the fake holds: the unit cases that
        use this are about a service rule, not about which symbol owns which
        bars."""
        return {symbol_id: self.get_symbol_coverage(symbol_id) for symbol_id in symbol_ids}

    def get_symbol_coverage(self, symbol_id: int) -> BarCoverage:
        del symbol_id
        return BarCoverage(
            first_date=self._trading_days[0] if self._trading_days else None,
            last_date=self._trading_days[-1] if self._trading_days else None,
            bar_count=len(self._trading_days),
        )
