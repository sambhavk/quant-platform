"""S-6.3 calendar rules. The repository is faked because the subject is the
service's own arithmetic over sessions, not a query (S-17)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.exceptions.calendar_coverage_error import CalendarCoverageError
from app.exceptions.calendar_range_error import CalendarRangeError
from app.services.trading_calendar_service import TradingCalendarService
from tests.support.fake_bar_repository import FakeBarRepository
from tests.support.fake_price_source import FakePriceSourceRepository
from tests.support.price_frames import RELIANCE_60D, load_price_frame

CALENDAR_SYMBOL = "^NSEI"
FIRST = date(2024, 1, 1)
LAST = date(2024, 3, 22)


def _weekdays(start: date, count: int) -> list[date]:
    days: list[date] = []
    cursor = start
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor += timedelta(days=1)
    return days


@pytest.fixture
def exchange() -> NseExchangeAdapter:
    return NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol=CALENDAR_SYMBOL,
            benchmark_symbol=CALENDAR_SYMBOL,
            trading_days_per_year=252,
        )
    )


def _service(
    exchange: NseExchangeAdapter, trading_days: list[date]
) -> tuple[TradingCalendarService, FakeBarRepository]:
    repository = FakeBarRepository(trading_days)
    price_source = FakePriceSourceRepository({CALENDAR_SYMBOL: load_price_frame(RELIANCE_60D)})
    return TradingCalendarService(repository, price_source, exchange), repository


def test_sync_calendar_takes_its_dates_from_the_calendar_instrument(
    exchange: NseExchangeAdapter,
) -> None:
    service, repository = _service(exchange, [])

    inserted = service.sync_calendar(FIRST, LAST)

    assert inserted == 60
    assert repository.get_trading_days(FIRST, LAST)[0] == FIRST


def test_a_second_sync_inserts_nothing(exchange: NseExchangeAdapter) -> None:
    service, _ = _service(exchange, [])
    service.sync_calendar(FIRST, LAST)

    assert service.sync_calendar(FIRST, LAST) == 0


def test_shift_counts_sessions_not_calendar_days(exchange: NseExchangeAdapter) -> None:
    """A ten-session shift across two weekends is 14 calendar days, which is
    why a purge gap counted in weekdays would be wrong (S-6.21)."""
    days = _weekdays(date(2024, 1, 1), 40)
    service, _ = _service(exchange, days)

    shifted = service.shift_trading_days(days[0], 10)

    assert shifted == days[10]
    assert (shifted - days[0]).days == 14


def test_shift_backwards_crosses_the_weekend(exchange: NseExchangeAdapter) -> None:
    days = _weekdays(date(2024, 1, 1), 40)
    service, _ = _service(exchange, days)

    assert service.shift_trading_days(days[20], -5) == days[15]


def test_shift_past_the_stored_calendar_is_rejected(exchange: NseExchangeAdapter) -> None:
    days = _weekdays(date(2024, 1, 1), 10)
    service, _ = _service(exchange, days)

    with pytest.raises(CalendarRangeError) as raised:
        service.shift_trading_days(days[-1], 5)
    assert raised.value.error_code == "ERR_CALENDAR_RANGE"


def test_shift_from_a_non_session_anchor_is_rejected(exchange: NseExchangeAdapter) -> None:
    days = _weekdays(date(2024, 1, 1), 10)
    service, _ = _service(exchange, days)
    saturday = date(2024, 1, 6)

    with pytest.raises(CalendarRangeError):
        service.shift_trading_days(saturday, -1)


def test_assert_covers_accepts_a_range_inside_the_calendar(
    exchange: NseExchangeAdapter,
) -> None:
    days = _weekdays(date(2024, 1, 1), 40)
    service, _ = _service(exchange, days)

    service.assert_covers(days[5], days[30])


def test_a_range_beyond_the_calendar_is_rejected(exchange: NseExchangeAdapter) -> None:
    """AC-cal-3: a range extending five days past the stored calendar."""
    days = _weekdays(date(2024, 1, 1), 40)
    service, _ = _service(exchange, days)

    with pytest.raises(CalendarCoverageError) as raised:
        service.assert_covers(days[5], days[-1] + timedelta(days=5))

    assert raised.value.error_code == "ERR_CALENDAR_NOT_COVERED"
    assert raised.value.details["calendar_reaches_end"] is False


def test_an_empty_calendar_covers_nothing(exchange: NseExchangeAdapter) -> None:
    service, _ = _service(exchange, [])

    with pytest.raises(CalendarCoverageError):
        service.assert_covers(FIRST, LAST)
