"""What a read fetches when the span it was asked for is not fully stored.

The subject is which windows the service decides to fetch, so ingestion is a
recorder: the service it stands in for would call out to the vendor, and the
rule being checked - never leave a symbol's history in disconnected pieces - is
about the boundaries of those windows, not about the bars that come back.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.models.api.bar_coverage import BarCoverage
from app.models.api.symbol_record import SymbolRecord
from app.services.bar_coverage_service import BarCoverageService
from app.services.trading_calendar_service import TradingCalendarService
from tests.support.fake_price_source import FakePriceSourceRepository
from tests.support.price_frames import RELIANCE_60D, load_price_frame
from tests.support.recording_bar_repository import RecordingBarRepository
from tests.support.recording_symbol_repository import RecordingSymbolRepository
from tests.support.recording_sync_service import RecordingSyncService

CALENDAR_SYMBOL = "^NSEI"
SYMBOL = "RELIANCE"
SYMBOL_ID = 7
VENDOR_KEY = "yfinance"
EXCHANGE_KEY = "NSE"
TRADING_DAYS_PER_YEAR = 252
SESSION_COUNT = 500
FIRST_SESSION = date(2023, 1, 2)
WEEKEND_START = 5
NO_BARS = 0
ONE_SESSION = 1
DAYS_PAST_THE_END = 30


def _sessions(start: date, count: int) -> list[date]:
    """Weekdays stand in for sessions: the service counts stored days, and a
    holiday would only change which dates the assertions name."""
    days: list[date] = []
    cursor = start
    while len(days) < count:
        if cursor.weekday() < WEEKEND_START:
            days.append(cursor)
        cursor += timedelta(days=1)
    return days


SESSIONS = _sessions(FIRST_SESSION, SESSION_COUNT)
CALENDAR_FRAME = {CALENDAR_SYMBOL: load_price_frame(RELIANCE_60D)}
EMPTY_COVERAGE = BarCoverage(first_date=None, last_date=None, bar_count=0)


@pytest.fixture
def exchange() -> NseExchangeAdapter:
    return NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol=CALENDAR_SYMBOL,
            benchmark_symbol=CALENDAR_SYMBOL,
            trading_days_per_year=TRADING_DAYS_PER_YEAR,
        )
    )


def _stored(first: date, last: date, bar_count: int) -> BarCoverage:
    return BarCoverage(first_date=first, last_date=last, bar_count=bar_count)


def _service(
    exchange: NseExchangeAdapter,
    coverage: BarCoverage,
    held_bars: int = NO_BARS,
    is_symbol_known: bool = True,
) -> tuple[BarCoverageService, RecordingSyncService]:
    bar_repository = RecordingBarRepository(SESSIONS, coverage, held_bars)
    sync_service = RecordingSyncService()
    record = (
        SymbolRecord(
            symbol=SYMBOL,
            vendor_symbol=f"{SYMBOL}.NS",
            exchange_key=EXCHANGE_KEY,
            vendor_key=VENDOR_KEY,
            id=SYMBOL_ID,
        )
        if is_symbol_known
        else None
    )
    service = BarCoverageService(
        bar_repository=bar_repository,
        symbol_repository=RecordingSymbolRepository(record),
        calendar_service=TradingCalendarService(
            bar_repository, FakePriceSourceRepository(CALENDAR_FRAME), exchange
        ),
        market_data_sync_service=sync_service,
        exchange=exchange,
    )
    return service, sync_service


def test_a_symbol_with_no_history_fetches_the_whole_span(
    exchange: NseExchangeAdapter,
) -> None:
    service, sync_service = _service(exchange, EMPTY_COVERAGE)

    service.ensure_covered(SYMBOL, SESSIONS[10], SESSIONS[40])

    assert sync_service.windows == [(SESSIONS[10], SESSIONS[40])]


def test_a_span_after_the_stored_history_is_fetched_from_the_last_stored_session(
    exchange: NseExchangeAdapter,
) -> None:
    """The reason the whole rule exists: fetching only the span asked for would
    leave the sessions between the two with no bars at all, and nothing later
    could tell that hole from a holiday."""
    service, sync_service = _service(exchange, _stored(SESSIONS[0], SESSIONS[100], 101))

    service.ensure_covered(SYMBOL, SESSIONS[300], SESSIONS[320])

    assert sync_service.windows == [(SESSIONS[100], SESSIONS[320])]


def test_a_span_before_the_stored_history_is_fetched_up_to_the_first_stored_session(
    exchange: NseExchangeAdapter,
) -> None:
    service, sync_service = _service(exchange, _stored(SESSIONS[200], SESSIONS[300], 101))

    service.ensure_covered(SYMBOL, SESSIONS[50], SESSIONS[80])

    assert sync_service.windows == [(SESSIONS[50], SESSIONS[200])]


def test_a_span_that_overhangs_both_ends_is_fetched_as_two_joined_windows(
    exchange: NseExchangeAdapter,
) -> None:
    service, sync_service = _service(exchange, _stored(SESSIONS[100], SESSIONS[200], 101))

    service.ensure_covered(SYMBOL, SESSIONS[20], SESSIONS[400])

    assert sync_service.windows == [
        (SESSIONS[20], SESSIONS[100]),
        (SESSIONS[200], SESSIONS[400]),
    ]


def test_a_span_already_held_fetches_nothing(exchange: NseExchangeAdapter) -> None:
    held = len(SESSIONS[100:151])
    service, sync_service = _service(
        exchange, _stored(SESSIONS[0], SESSIONS[300], 301), held_bars=held
    )

    service.ensure_covered(SYMBOL, SESSIONS[100], SESSIONS[150])

    assert sync_service.windows == []


def test_a_hole_inside_the_stored_range_is_refetched(exchange: NseExchangeAdapter) -> None:
    """History written before the contiguity rule, or around a calendar that
    has since grown: the edges look covered and the middle is short."""
    held = len(SESSIONS[100:151]) - ONE_SESSION
    service, sync_service = _service(
        exchange, _stored(SESSIONS[0], SESSIONS[300], 300), held_bars=held
    )

    service.ensure_covered(SYMBOL, SESSIONS[100], SESSIONS[150])

    assert sync_service.windows == [(SESSIONS[100], SESSIONS[150])]


def test_a_span_reaching_past_the_last_session_stops_at_the_last_session(
    exchange: NseExchangeAdapter,
) -> None:
    """A plot defaults its end to today, and a window can be asked for that
    runs past the last session the calendar holds. Fetching to the requested
    date would ask the vendor for sessions that do not exist."""
    service, sync_service = _service(exchange, _stored(SESSIONS[0], SESSIONS[100], 101))
    beyond = SESSIONS[-1] + timedelta(days=DAYS_PAST_THE_END)

    service.ensure_covered(SYMBOL, SESSIONS[200], beyond)

    assert sync_service.windows == [(SESSIONS[100], SESSIONS[-1])]


def test_a_ticker_with_no_symbol_row_fetches_nothing(exchange: NseExchangeAdapter) -> None:
    """Creating the row is the Tickers screen's decision; the reader's own
    unknown-symbol refusal is the answer here."""
    service, sync_service = _service(exchange, EMPTY_COVERAGE, is_symbol_known=False)

    service.ensure_covered(SYMBOL, SESSIONS[10], SESSIONS[40])

    assert sync_service.windows == []
