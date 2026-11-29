"""An in-memory BarRepository for unit cases whose subject is a service rule
rather than a query. Integration cases use the real Postgres repository, never
this (S-17)."""

from __future__ import annotations

from datetime import date

import pandas as pd

from app.domain.market.timeframe import Timeframe
from app.exceptions.missing_bar_data_error import MissingBarDataError
from app.models.api.bar_coverage import BarCoverage
from app.models.api.bar_upsert_result import BarUpsertResult
from app.repositories.bar_repository import BarRepository


class FakeBarRepository(BarRepository):
    def __init__(self, trading_days: list[date] | None = None) -> None:
        self._trading_days: list[date] = sorted(trading_days or [])
        self.frames: dict[str, pd.DataFrame] = {}
        self.upserts: list[tuple[int, pd.DataFrame]] = []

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

    def get_symbol_coverage(self, symbol_id: int) -> BarCoverage:
        del symbol_id
        return BarCoverage(
            first_date=self._trading_days[0] if self._trading_days else None,
            last_date=self._trading_days[-1] if self._trading_days else None,
            bar_count=len(self._trading_days),
        )
