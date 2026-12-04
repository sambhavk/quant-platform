"""The window validator against a calendar fixture that includes a four-day closure, so a
purge gap counted in weekdays would pass where a gap counted in sessions must
fail."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.config.settings import Settings
from app.constants.search import MINIMUM_PERIOD_TRADING_DAYS
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.labeling.label_horizon import LabelHorizon
from app.exceptions.insufficient_purge_error import InsufficientPurgeError
from app.exceptions.inverted_period_error import InvertedPeriodError
from app.exceptions.non_trading_day_error import NonTradingDayError
from app.exceptions.overlapping_window_error import OverlappingWindowError
from app.exceptions.period_too_short_error import PeriodTooShortError
from app.models.api.period_set import PeriodSet
from app.services.null_bar_coverage import NullBarCoverage
from app.services.trading_calendar_service import TradingCalendarService
from app.services.window_validator import LABEL_HORIZON_TRADING_DAYS, WindowValidator
from tests.support.fake_bar_repository import FakeBarRepository
from tests.support.fake_price_source import FakePriceSourceRepository

EXCHANGE_KEY = "NSE"
# The shipped purge, which must cover the label horizon: a smaller value is
# refused outright, so it cannot be used to exercise the gap checks.
PURGE_TRADING_DAYS = LABEL_HORIZON_TRADING_DAYS
SHORT_PURGE_TRADING_DAYS = LABEL_HORIZON_TRADING_DAYS - 1
# A version that reaches further forward than the shipped purge covers, and
# one that reaches less far than it.
LONG_FORWARD_DAYS = 20
SHORT_FORWARD_DAYS = 3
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
def calendar_service() -> TradingCalendarService:
    repository = FakeBarRepository(SESSIONS)
    exchange = NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol="^NSEI", benchmark_symbol="^NSEI", trading_days_per_year=252
        )
    )
    return TradingCalendarService(repository, FakePriceSourceRepository({}), exchange)


@pytest.fixture
def validator(calendar_service: TradingCalendarService) -> WindowValidator:
    return WindowValidator(calendar_service, PURGE_TRADING_DAYS, NullBarCoverage())


def _periods(
    training: tuple[int, int] = (0, 100),
    validation: tuple[int, int] = (111, 200),
    test: tuple[int, int] | None = (211, 300),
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
    """The validation period starts on the purge-th session after
    the training end."""
    periods = _periods(training=(0, 100), validation=(111, 200))

    validator.validate_version_periods(periods, EXCHANGE_KEY)

    assert validator.sessions_after(periods.training_end, periods.validation_start) == (
        PURGE_TRADING_DAYS
    )


def test_one_session_short_of_the_purge_is_rejected(validator: WindowValidator) -> None:
    with pytest.raises(InsufficientPurgeError) as raised:
        validator.validate_version_periods(_periods(validation=(110, 200)), EXCHANGE_KEY)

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
        validation_start=SESSIONS[111],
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
        validation_start=SESSIONS[111],
        validation_end=SESSIONS[200],
    )

    with pytest.raises(NonTradingDayError) as raised:
        validator.validate_version_periods(periods, EXCHANGE_KEY)

    assert raised.value.details == {
        "period": "training",
        "bound": "start_date",
        "date": str(sunday),
        "exchange_key": EXCHANGE_KEY,
        "reason": "not_a_trading_session",
        "nearest_session": str(date(2020, 1, 3)),
    }


def test_the_nearest_session_is_the_one_preceding_a_closure(validator: WindowValidator) -> None:
    """The four-day Diwali closure: the suggestion must be the last session
    before it, never the first one after, so an end bound cannot grow."""
    closure_day = DIWALI_CLOSURE_START + timedelta(days=DIWALI_CLOSURE_DAYS - 1)
    session_before_closure = max(session for session in SESSIONS if session < DIWALI_CLOSURE_START)

    with pytest.raises(NonTradingDayError) as raised:
        validator.validate_standalone_window(SESSIONS[0], closure_day, EXCHANGE_KEY)

    assert raised.value.error_code == "ERR_PERIOD_NOT_TRADING_DAY"
    assert raised.value.details["bound"] == "end_date"
    assert raised.value.details["reason"] == "not_a_trading_session"
    assert raised.value.details["nearest_session"] == str(session_before_closure)


def test_no_nearest_session_leaves_the_key_out(validator: WindowValidator) -> None:
    """Before the first stored session there is nothing to suggest, and a
    guess would be worse than silence."""
    before_the_calendar = FIRST_SESSION - timedelta(days=30)

    with pytest.raises(NonTradingDayError) as raised:
        validator.validate_standalone_window(before_the_calendar, SESSIONS[100], EXCHANGE_KEY)

    assert raised.value.details["bound"] == "start_date"
    assert raised.value.details["reason"] == "not_a_trading_session"
    assert "nearest_session" not in raised.value.details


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
    periods = _periods(training=(0, short_end), validation=(111, 200))

    with pytest.raises(PeriodTooShortError) as raised:
        validator.validate_version_periods(periods, EXCHANGE_KEY)

    assert raised.value.details["period"] == "training"
    assert raised.value.details["minimum_period_trading_days"] == MINIMUM_PERIOD_TRADING_DAYS


def test_a_legal_test_window_is_accepted(validator: WindowValidator) -> None:
    validator.validate_test_window(_periods(), EXCHANGE_KEY)


def test_a_test_window_too_close_to_validation_is_rejected(validator: WindowValidator) -> None:
    with pytest.raises(InsufficientPurgeError) as raised:
        validator.validate_test_window(_periods(test=(201, 300)), EXCHANGE_KEY)

    assert raised.value.details["boundary"] == "validation->test"


def test_a_test_window_overlapping_training_is_rejected(validator: WindowValidator) -> None:
    """A test window inside the training period is the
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


def test_a_purge_shorter_than_the_label_horizon_is_refused(
    calendar_service: TradingCalendarService,
) -> None:
    """The defect this guards: a forward-return label spanning forward_days
    bars and entered execution_delay_days later needs that many clear
    sessions, so a smaller purge leaks however well the windows are placed.
    The error has to name both numbers or the operator cannot act on it."""
    validator = WindowValidator(calendar_service, SHORT_PURGE_TRADING_DAYS, NullBarCoverage())

    with pytest.raises(InsufficientPurgeError) as raised:
        validator.validate_version_periods(_periods(), EXCHANGE_KEY)

    assert raised.value.details["reason"] == "purge_shorter_than_label_horizon"
    assert raised.value.details["purge_trading_days"] == SHORT_PURGE_TRADING_DAYS
    assert raised.value.details["label_horizon_trading_days"] == LABEL_HORIZON_TRADING_DAYS
    assert (
        raised.value.details["forward_days"] + raised.value.details["execution_delay_days"]
        == LABEL_HORIZON_TRADING_DAYS
    )


def test_a_short_purge_is_refused_for_the_test_window_too(
    calendar_service: TradingCalendarService,
) -> None:
    """Both entry points, because the test window is the one a run supplies
    and the one a flattering result would come from."""
    validator = WindowValidator(calendar_service, SHORT_PURGE_TRADING_DAYS, NullBarCoverage())

    with pytest.raises(InsufficientPurgeError) as raised:
        validator.validate_test_window(_periods(), EXCHANGE_KEY)

    assert raised.value.details["reason"] == "purge_shorter_than_label_horizon"


def test_the_shipped_purge_covers_the_label_horizon() -> None:
    """The setting ships at or above the horizon; otherwise every ML version
    in a default install is refused."""
    assert Settings().purge_trading_days >= LABEL_HORIZON_TRADING_DAYS


def test_a_version_whose_label_reaches_past_the_purge_is_refused(
    validator: WindowValidator,
) -> None:
    """The leak the shipped-default check alone would miss: the purge covers
    the default horizon, so the windows look legal, while this version's label
    reads nine sessions into the next period."""
    horizon = LabelHorizon(forward_days=LONG_FORWARD_DAYS)
    assert horizon.trading_days > PURGE_TRADING_DAYS, "the fixture must out-reach the purge"

    with pytest.raises(InsufficientPurgeError) as raised:
        validator.validate_version_periods(_periods(), EXCHANGE_KEY, horizon)

    assert raised.value.details["reason"] == "purge_shorter_than_label_horizon"
    assert raised.value.details["forward_days"] == LONG_FORWARD_DAYS
    assert raised.value.details["label_horizon_trading_days"] == horizon.trading_days
    assert raised.value.details["purge_trading_days"] == PURGE_TRADING_DAYS


def test_a_version_whose_label_reaches_less_far_is_accepted(validator: WindowValidator) -> None:
    """A shorter forward return needs less purging, not more: the version's
    own horizon is the bar, not the shipped one."""
    validator.validate_version_periods(
        _periods(), EXCHANGE_KEY, LabelHorizon(forward_days=SHORT_FORWARD_DAYS)
    )


def test_the_test_window_is_judged_against_the_version_horizon_too(
    validator: WindowValidator,
) -> None:
    with pytest.raises(InsufficientPurgeError) as raised:
        validator.validate_test_window(
            _periods(), EXCHANGE_KEY, LabelHorizon(forward_days=LONG_FORWARD_DAYS)
        )

    assert raised.value.details["forward_days"] == LONG_FORWARD_DAYS
