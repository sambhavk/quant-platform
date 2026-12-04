"""How much of a window's stored history is real rather than carried.

`is_filled` is set by ingestion on every session the vendor did not supply and
was read by nothing, so a window held together by carried prices was
indistinguishable from one fetched in full. The cases here are about that
distinction and about its one honest absence: a window with no stored bars
reports nothing, because zero carried bars out of zero bars would read as a
clean window.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.services.bar_quality_service import BarQualityService
from app.services.trading_calendar_service import TradingCalendarService
from tests.support.fake_bar_repository import FakeBarRepository
from tests.support.fake_price_source import FakePriceSourceRepository

SYMBOL = "RELIANCE"
CALENDAR_SYMBOL = "^NSEI"
TRADING_DAYS_PER_YEAR = 252
FIRST_SESSION = date(2024, 1, 1)
SESSION_COUNT = 10
CARRIED_SESSION_COUNT = 3
NO_BARS = 0


def _sessions(count: int) -> list[date]:
    """Consecutive days stand in for sessions: the service counts what the
    calendar returns, and a holiday would only change which dates appear."""
    return [FIRST_SESSION + timedelta(days=offset) for offset in range(count)]


SESSIONS = _sessions(SESSION_COUNT)
WINDOW_START = SESSIONS[0]
WINDOW_END = SESSIONS[-1]


@pytest.fixture
def bars() -> FakeBarRepository:
    return FakeBarRepository(list(SESSIONS))


@pytest.fixture
def service(bars: FakeBarRepository) -> BarQualityService:
    exchange = NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol=CALENDAR_SYMBOL,
            benchmark_symbol=CALENDAR_SYMBOL,
            trading_days_per_year=TRADING_DAYS_PER_YEAR,
        )
    )
    return BarQualityService(
        bars, TradingCalendarService(bars, FakePriceSourceRepository({}), exchange)
    )


def test_counts_carried_bars_against_the_window(
    bars: FakeBarRepository, service: BarQualityService
) -> None:
    bars.bar_dates = list(SESSIONS)
    bars.filled_bar_dates = SESSIONS[:CARRIED_SESSION_COUNT]

    quality = service.for_window(SYMBOL, WINDOW_START, WINDOW_END)

    assert quality is not None
    assert quality.session_count == SESSION_COUNT
    assert quality.bar_count == SESSION_COUNT
    assert quality.filled_bar_count == CARRIED_SESSION_COUNT
    assert quality.real_bar_count == SESSION_COUNT - CARRIED_SESSION_COUNT


def test_a_fully_fetched_window_reports_no_carried_bars(
    bars: FakeBarRepository, service: BarQualityService
) -> None:
    """Zero is a real answer here and must not be confused with the absent one
    below: the window is stored, and none of it is invented."""
    bars.bar_dates = list(SESSIONS)

    quality = service.for_window(SYMBOL, WINDOW_START, WINDOW_END)

    assert quality is not None
    assert quality.filled_bar_count == NO_BARS
    assert quality.real_bar_count == SESSION_COUNT


def test_a_window_with_nothing_stored_reports_absent_rather_than_zero(
    service: BarQualityService,
) -> None:
    """The requirement a run written before any of this existed turns on: no
    bars means no statement about them, not a clean window."""
    assert service.for_window(SYMBOL, WINDOW_START, WINDOW_END) is None


def test_counts_only_bars_inside_the_window(
    bars: FakeBarRepository, service: BarQualityService
) -> None:
    """A run's window is a slice of a symbol's history, so carried bars either
    side of it say nothing about the run."""
    bars.bar_dates = list(SESSIONS)
    bars.filled_bar_dates = [SESSIONS[0], SESSIONS[-1]]

    quality = service.for_window(SYMBOL, SESSIONS[1], SESSIONS[-2])

    assert quality is not None
    assert quality.filled_bar_count == NO_BARS
