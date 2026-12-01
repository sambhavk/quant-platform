"""S-6.21 against a calendar fixture that includes a four-day closure, so a
purge gap counted in weekdays would pass where a gap counted in sessions must
fail."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.constants.search import MINIMUM_PERIOD_TRADING_DAYS
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.exceptions.insufficient_purge_error import InsufficientPurgeError
from app.exceptions.inverted_period_error import InvertedPeriodError
from app.exceptions.non_trading_day_error import NonTradingDayError
from app.exceptions.overlapping_window_error import OverlappingWindowError
from app.exceptions.period_too_short_error import PeriodTooShortError
from app.models.api.period_set import PeriodSet
from app.services.null_bar_coverage import NullBarCoverage
from app.services.trading_calendar_service import TradingCalendarService
from app.services.window_validator import WindowValidator
from tests.support.fake_bar_repository import FakeBarRepository
from tests.support.fake_price_source import FakePriceSourceRepository

EXCHANGE_KEY = "NSE"
PURGE_TRADING_DAYS = 10
SESSION_COUNT = 600
FIRST_SESSION = date(2020, 1, 1)
DIWALI_CLOSURE_START = date(2021, 11, 1)
DIWALI_CLOSURE_DAYS = 4


def _calendar() -> list[date]:
    """Weekdays, minus a four-day closure, so the session count and the
    weekday count genuinely differ."""
    closure = {
        DIWALI_CLOSURE_START + timedelta(days=offset) for offset in range(DIWALI_CLOSURE_DAYS)
    }
    sessions: list[date] = []
    cursor = FIRST_SESSION
    while len(sessions) < SESSION_COUNT:
        if cursor.weekday() < 5 and cursor not in closure:
            sessions.append(cursor)
        cursor += timedelta(days=1)
    return sessions


SESSIONS = _calendar()


@pytest.fixture
def validator() -> WindowValidator:
    repository = FakeBarRepository(SESSIONS)
    exchange = NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol="^NSEI", benchmark_symbol="^NSEI", trading_days_per_year=252
        )
    )
    calendar_service = TradingCalendarService(repository, FakePriceSourceRepository({}), exchange)
    return WindowValidator(calendar_service, PURGE_TRADING_DAYS, NullBarCoverage())


def _periods(
    training: tuple[int, int] = (0, 100),
    validation: tuple[int, int] = (110, 200),
    test: tuple[int, int] | None = (210, 300),
) -> PeriodSet:
    return PeriodSet(
        training_start=SESSIONS[training[0]],
        training_end=SESSIONS[training[1]],
        validation_start=SESSIONS[validation[0]],
        validation_end=SESSIONS[validation[1]],
        test_start=SESSIONS[test[0]] if test else None,
        test_end=SESSIONS[test[1]] if test else None,
    )


def test_a_gap_of_exactly_the_purge_is_accepted(validator: WindowValidator) -> None:
    """AC-per-1: the validation period starts on the tenth session after the
    training end."""
    periods = _periods(training=(0, 100), validation=(110, 200))

    validator.validate_version_periods(periods, EXCHANGE_KEY)

    assert validator.sessions_after(periods.training_end, periods.validation_start) == (
        PURGE_TRADING_DAYS
    )


def test_one_session_short_of_the_purge_is_rejected(validator: WindowValidator) -> None:
    """AC-per-2."""
    with pytest.raises(InsufficientPurgeError) as raised:
        validator.validate_version_periods(_periods(validation=(109, 200)), EXCHANGE_KEY)

    assert raised.value.error_code == "ERR_INSUFFICIENT_PURGE"
    assert raised.value.details["boundary"] == "training->validation"
    assert raised.value.details["trading_days_after"] == PURGE_TRADING_DAYS - 1


def test_the_gap_is_counted_in_sessions_not_weekdays(validator: WindowValidator) -> None:
    """Across the four-day closure the same purge spans more calendar days,
    which is the whole reason the calendar is consulted."""
    training_end_index = SESSIONS.index(date(2021, 10, 29))
    periods = _periods(
        training=(training_end_index - 100, training_end_index),
        validation=(training_end_index + PURGE_TRADING_DAYS, training_end_index + 100),
    )

    validator.validate_version_periods(periods, EXCHANGE_KEY)

    calendar_days = (periods.validation_start - periods.training_end).days
    assert calendar_days > PURGE_TRADING_DAYS + 4


def test_an_inverted_period_is_rejected_first(validator: WindowValidator) -> None:
    periods = PeriodSet(
        training_start=SESSIONS[100],
        training_end=SESSIONS[0],
        validation_start=SESSIONS[110],
        validation_end=SESSIONS[200],
    )

    with pytest.raises(InvertedPeriodError) as raised:
        validator.validate_version_periods(periods, EXCHANGE_KEY)

    assert raised.value.details["period"] == "training"


def test_a_bound_that_is_not_a_session_is_rejected(validator: WindowValidator) -> None:
    """A Sunday is not a date the calendar holds, and a period boundary that
    never traded has no bar to anchor it."""
    sunday = date(2020, 1, 5)
    periods = PeriodSet(
        training_start=sunday,
        training_end=SESSIONS[100],
        validation_start=SESSIONS[110],
        validation_end=SESSIONS[200],
    )

    with pytest.raises(NonTradingDayError) as raised:
        validator.validate_version_periods(periods, EXCHANGE_KEY)

    assert raised.value.details == {
        "period": "training",
        "bound": "start_date",
        "date": str(sunday),
        "exchange_key": EXCHANGE_KEY,
    }


def test_overlapping_periods_are_rejected(validator: WindowValidator) -> None:
    periods = PeriodSet(
        training_start=SESSIONS[0],
        training_end=SESSIONS[150],
        validation_start=SESSIONS[100],
        validation_end=SESSIONS[250],
    )

    with pytest.raises(OverlappingWindowError) as raised:
        validator.validate_version_periods(periods, EXCHANGE_KEY)

    assert raised.value.details["periods"] == ["training", "validation"]


def test_a_period_shorter_than_the_minimum_is_rejected(validator: WindowValidator) -> None:
    """Without this a one-bar validation period would produce a standard error
    of zero and put every trial inside the band."""
    short_end = MINIMUM_PERIOD_TRADING_DAYS - 2
    periods = _periods(training=(0, short_end), validation=(110, 200))

    with pytest.raises(PeriodTooShortError) as raised:
        validator.validate_version_periods(periods, EXCHANGE_KEY)

    assert raised.value.details["period"] == "training"
    assert raised.value.details["minimum_period_trading_days"] == MINIMUM_PERIOD_TRADING_DAYS


def test_a_legal_test_window_is_accepted(validator: WindowValidator) -> None:
    validator.validate_test_window(_periods(), EXCHANGE_KEY)


def test_a_test_window_too_close_to_validation_is_rejected(validator: WindowValidator) -> None:
    """AC-per-3."""
    with pytest.raises(InsufficientPurgeError) as raised:
        validator.validate_test_window(_periods(test=(201, 300)), EXCHANGE_KEY)

    assert raised.value.details["boundary"] == "validation->test"


def test_a_test_window_overlapping_training_is_rejected(validator: WindowValidator) -> None:
    """AC-leak-3's unit half: a test window inside the training period is the
    look-ahead case that invalidates the whole result."""
    with pytest.raises(OverlappingWindowError) as raised:
        validator.validate_test_window(_periods(test=(50, 300)), EXCHANGE_KEY)

    assert "training" in raised.value.details["periods"]


def test_a_missing_test_window_is_refused_rather_than_skipped(
    validator: WindowValidator,
) -> None:
    with pytest.raises(InvertedPeriodError) as raised:
        validator.validate_test_window(_periods(test=None), EXCHANGE_KEY)

    assert raised.value.details["reason"] == "missing_dates"
