"""A bar repository whose stored calendar and coverage are set per case."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import pandas as pd

from app.constants.market import CLOSE_COLUMN, DATE_INDEX_NAME
from app.domain.market.timeframe import Timeframe
from app.exceptions.missing_bar_data_error import MissingBarDataError
from app.models.api.bar_coverage import BarCoverage
from app.models.api.bar_storage_row import BarStorageRow
from app.models.api.bar_upsert_result import BarUpsertResult
from app.repositories.bar_repository import BarRepository


class RecordingBarRepository(BarRepository):
    """What a case decides a database already holds: a list of sessions, one
    symbol's coverage, and how many bars it holds inside any asked-for span.

    Separate from FakeBarRepository, which derives coverage from its calendar:
    the cases that need this one are about the difference between the two.
    """

    def __init__(
        self,
        trading_days: list[date],
        coverage: BarCoverage,
        held_bars: int = 0,
        join_closes: Sequence[float] | None = None,
        held_filled_bars: int = 0,
    ) -> None:
        self._trading_days = trading_days
        self._coverage = coverage
        self._held_bars = held_bars
        self._join_closes = list(join_closes or [])
        self._held_filled_bars = held_filled_bars

    @property
    def timeframe(self) -> Timeframe:
        return Timeframe.DAILY

    def upsert_bars(self, symbol_id: int, bars: pd.DataFrame) -> BarUpsertResult:
        raise NotImplementedError

    def get_close_series(self, symbol: str, start_date: date, end_date: date) -> pd.Series:
        raise NotImplementedError

    def get_bar_frame(
        self, symbol: str, start_date: date, end_date: date, columns: tuple[str, ...]
    ) -> pd.DataFrame:
        """One close per call, from the sequence the case supplied: the
        adjustment-join probe reads the same session before and after the
        write, so two entries are what a basis change looks like. An exhausted
        sequence means the session is not stored, which is the refusal the real
        repository raises."""
        del end_date, columns
        if not self._join_closes:
            raise MissingBarDataError(details={"symbol": symbol})
        frame = pd.DataFrame({CLOSE_COLUMN: [self._join_closes.pop(0)]})
        frame.index = pd.DatetimeIndex([pd.Timestamp(start_date)], name=DATE_INDEX_NAME)
        return frame

    def insert_trading_days(self, trade_dates: list[date]) -> int:
        """Accepted and ignored: the stored calendar of these cases is fixed,
        and a span ending past its last session makes the calendar sync - which
        is how a new session appears, and must not fail the case."""
        del trade_dates
        return 0

    def get_trading_days(self, start_date: date, end_date: date) -> list[date]:
        return [day for day in self._trading_days if start_date <= day <= end_date]

    def count_bars(self, symbol: str, start_date: date, end_date: date) -> int:
        del symbol, start_date, end_date
        return self._held_bars

    def count_filled_bars(self, symbol: str, start_date: date, end_date: date) -> int:
        del symbol, start_date, end_date
        return self._held_filled_bars

    def list_bar_storage(self, limit: int, offset: int) -> tuple[BarStorageRow, ...]:
        raise NotImplementedError

    def count_stored_symbols(self) -> int:
        raise NotImplementedError

    def delete_symbol_bars(self, symbol_id: int) -> int:
        raise NotImplementedError

    def list_coverage(self, symbol_ids: Sequence[int]) -> dict[int, BarCoverage]:
        return dict.fromkeys(symbol_ids, self._coverage)

    def get_symbol_coverage(self, symbol_id: int) -> BarCoverage:
        del symbol_id
        return self._coverage
