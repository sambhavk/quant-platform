"""The NSE trading-day calendar (S-6.3). The calendar instrument comes from
exchange.calendar_source_symbol, never from a module constant (A-3)."""

from __future__ import annotations

from datetime import date

from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.exceptions.calendar_coverage_error import CalendarCoverageError
from app.exceptions.calendar_range_error import CalendarRangeError
from app.repositories.bar_repository import BarRepository
from app.repositories.price_source_repository import PriceSourceRepository


class TradingCalendarService:
    def __init__(
        self,
        bar_repository: BarRepository,
        price_source: PriceSourceRepository,
        exchange: ExchangeAdapter,
    ) -> None:
        self._bar_repository = bar_repository
        self._price_source = price_source
        self._exchange = exchange

    def sync_calendar(self, start_date: date, end_date: date) -> int:
        """The session dates are the index of the calendar instrument's own
        bars, so a holiday needs no hand-maintained list."""
        vendor_symbol = self._exchange.to_vendor_symbol(
            self._exchange.calendar_source_symbol, self._price_source.vendor_key
        )
        bars = self._price_source.fetch_bars(vendor_symbol, Timeframe.DAILY, start_date, end_date)
        trade_dates = [timestamp.date() for timestamp in bars.index]
        return self._bar_repository.insert_trading_days(trade_dates)

    def get_trading_days(self, start_date: date, end_date: date) -> list[date]:
        return self._bar_repository.get_trading_days(start_date, end_date)

    def shift_trading_days(self, anchor: date, offset: int) -> date:
        """Counts sessions, not calendar days, which is what a purge gap and a
        warmup window both need (R-13, S-6.5)."""
        self._assert_is_trading_day(anchor)
        if offset == 0:
            return anchor
        if offset < 0:
            earlier = self._bar_repository.get_trading_days(date.min, anchor)
            if len(earlier) < abs(offset) + 1:
                raise CalendarRangeError(
                    details={"anchor": str(anchor), "offset": offset, "direction": "backward"}
                )
            return earlier[offset - 1]
        later = self._bar_repository.get_trading_days(anchor, date.max)
        if len(later) < offset + 1:
            raise CalendarRangeError(
                details={"anchor": str(anchor), "offset": offset, "direction": "forward"}
            )
        return later[offset]

    def assert_covers(self, start_date: date, end_date: date) -> None:
        """Covered means the stored calendar reaches past both boundaries, not
        merely that it holds some day inside them: a calendar synced only to
        last year would otherwise pass for a range ending today."""
        inside = self._bar_repository.get_trading_days(start_date, end_date)
        reaches_before = self._bar_repository.get_trading_days(date.min, start_date)
        reaches_after = self._bar_repository.get_trading_days(end_date, date.max)
        if inside and reaches_before and reaches_after:
            return
        raise CalendarCoverageError(
            details={
                "start_date": str(start_date),
                "end_date": str(end_date),
                "stored_days_in_range": len(inside),
                "calendar_reaches_start": bool(reaches_before),
                "calendar_reaches_end": bool(reaches_after),
            }
        )

    def _assert_is_trading_day(self, anchor: date) -> None:
        if not self._bar_repository.get_trading_days(anchor, anchor):
            raise CalendarRangeError(details={"anchor": str(anchor), "offset": 0})
