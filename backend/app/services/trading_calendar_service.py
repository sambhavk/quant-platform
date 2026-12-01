"""The NSE trading-day calendar (S-6.3). The calendar instrument comes from
exchange.calendar_source_symbol, never from a module constant (A-3).

`ensure_covers` syncs the span it was asked about when the stored sessions fall
short of it, so asking to work on a year nobody has opened before is a fetch
rather than a refusal. It is an explicit call and not a hook inside
`get_trading_days`, because a vendor fetch hidden inside a read would fire from
inside loops that call it per boundary.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.constants.market import CALENDAR_DAYS_PER_SESSION, CALENDAR_SYNC_MARGIN_DAYS
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.exceptions.calendar_coverage_error import CalendarCoverageError
from app.exceptions.calendar_range_error import CalendarRangeError
from app.repositories.bar_repository import BarRepository
from app.repositories.price_source_repository import PriceSourceRepository

FIRST_STORED = 0
LAST_STORED = -1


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

    def covers(self, start_date: date, end_date: date, lookback_sessions: int = 0) -> bool:
        """Covered means the stored calendar reaches past both boundaries, not
        merely that it holds some day inside them: a calendar synced only to
        last year would otherwise pass for a range ending today.

        `lookback_sessions` is what an indicator warmup needs behind the start:
        a calendar that begins on the start date itself covers the range and
        still cannot shift back a single session (S-6.5).
        """
        inside = self._bar_repository.get_trading_days(start_date, end_date)
        before = self._bar_repository.get_trading_days(date.min, start_date)
        reaches_after = self._bar_repository.get_trading_days(end_date, date.max)
        return bool(inside) and len(before) > lookback_sessions and bool(reaches_after)

    def ensure_covers(self, start_date: date, end_date: date, lookback_sessions: int = 0) -> None:
        """Sync the calendar when the stored sessions fall short of the span.

        The sync reaches wider than the span on both sides so that the result
        satisfies `covers`, and wider still on the left by whatever warmup the
        caller declared. Sessions already stored are ignored by the insert, so
        asking for a span that is mostly held costs one vendor call and no
        writes.

        It also joins what is stored. A calendar left in two pieces is worse
        than one that is short: bars are aligned to the sessions the calendar
        holds, so a run of dates with no sessions in it silently becomes a run
        of dates with no bars, and every later coverage check reads that hole
        as a long holiday.

        Called through the BarCoverage seam, so whether a read is allowed to
        reach the vendor at all is decided by which coverage object is wired,
        not here.
        """
        if self.covers(start_date, end_date, lookback_sessions):
            return
        margin = timedelta(days=CALENDAR_SYNC_MARGIN_DAYS)
        lookback = timedelta(days=lookback_sessions * CALENDAR_DAYS_PER_SESSION)
        sync_start, sync_end = self._joined_with_stored(
            start_date - margin - lookback, end_date + margin
        )
        self.sync_calendar(sync_start, sync_end)

    def _joined_with_stored(self, start_date: date, end_date: date) -> tuple[date, date]:
        """Widen a sync window to the whole span the calendar already reaches
        over, so one sync leaves one continuous calendar.

        Widening only as far as the nearest stored session would be enough to
        join the new piece on, and would leave any hole already in the middle
        where it was - and a hole in the calendar is invisible: those dates
        read as a long holiday, and every bar fetch aligns to the sessions the
        calendar holds, so the bars get the same hole. Re-asking for the whole
        span costs one vendor call, and the insert ignores every session it
        already has.
        """
        stored = self._bar_repository.get_trading_days(date.min, date.max)
        if not stored:
            return start_date, end_date
        return min(start_date, stored[FIRST_STORED]), max(end_date, stored[LAST_STORED])

    def assert_covers(self, start_date: date, end_date: date) -> None:
        """Covered as `covers` defines it, as a refusal rather than a boolean:
        the one place a caller that cannot fetch reports the gap."""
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
