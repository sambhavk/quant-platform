"""The split preview at the purge settings the API can be
configured with.

A purge of zero is no longer one of them. It once gave the periods the whole
window, and that behaviour is gone: a purge shorter than the label horizon
leaks whatever the windows are, so WindowValidator refuses it before any
window is measured and the settings field will not hold it. The removal is
asserted below rather than dropped, so a purge of zero quietly becoming legal
again fails here.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.config.settings import Settings
from app.constants.errors import (
    DETAIL_KEY_BOUND,
    DETAIL_KEY_EXECUTION_DELAY_DAYS,
    DETAIL_KEY_FORWARD_DAYS,
    DETAIL_KEY_LABEL_HORIZON_TRADING_DAYS,
    DETAIL_KEY_NEAREST_SESSION,
    DETAIL_KEY_PURGE_TRADING_DAYS,
    DETAIL_KEY_REASON,
    PERIOD_BOUND_REASON_NOT_A_SESSION,
    PERIOD_BOUND_REASON_OUTSIDE_WINDOW,
    PERIOD_BOUND_TRAINING_END,
    PERIOD_BOUND_VALIDATION_END,
    PURGE_REASON_SHORTER_THAN_LABEL_HORIZON,
)
from app.constants.periods import SPLIT_KEY_60_20_20, SPLIT_KEY_CUSTOM
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.exceptions.insufficient_purge_error import InsufficientPurgeError
from app.exceptions.non_trading_day_error import NonTradingDayError
from app.models.api.period_set_request import PeriodSetRequest
from app.services.null_bar_coverage import NullBarCoverage
from app.services.period_set_planner import PeriodSetPlanner
from app.services.trading_calendar_service import TradingCalendarService
from app.services.window_validator import LABEL_HORIZON_TRADING_DAYS, WindowValidator
from tests.support.fake_bar_repository import FakeBarRepository
from tests.support.fake_price_source import FakePriceSourceRepository

EXCHANGE_KEY = "NSE"
SESSION_COUNT = 500
FIRST_SESSION = date(2020, 1, 1)
SYMBOL = "RELIANCE"
NO_PURGE = 0
ADJACENT_GAP = 1
SHIPPED_PURGE = LABEL_HORIZON_TRADING_DAYS
FRIDAY = 4
DAY_AFTER = 1
EARLY_CUT_INDEX = 199
LATE_CUT_INDEX = 399


def _calendar() -> list[date]:
    sessions: list[date] = []
    cursor = FIRST_SESSION
    while len(sessions) < SESSION_COUNT:
        if cursor.weekday() < 5:
            sessions.append(cursor)
        cursor += timedelta(days=1)
    return sessions


SESSIONS = _calendar()


def _planner(purge_trading_days: int) -> PeriodSetPlanner:
    calendar_service = TradingCalendarService(
        FakeBarRepository(SESSIONS),
        FakePriceSourceRepository({}),
        NseExchangeAdapter(
            ExchangeSettings(
                calendar_source_symbol="^NSEI", benchmark_symbol="^NSEI", trading_days_per_year=252
            )
        ),
    )
    return PeriodSetPlanner(
        calendar_service,
        WindowValidator(calendar_service, purge_trading_days, NullBarCoverage()),
        NullBarCoverage(),
        EXCHANGE_KEY,
    )


def _request() -> PeriodSetRequest:
    return PeriodSetRequest(
        symbol=SYMBOL,
        timeframe=Timeframe.DAILY,
        start_date=SESSIONS[0],
        end_date=SESSIONS[-1],
        split_key=SPLIT_KEY_60_20_20,
    )


def test_the_periods_never_touch() -> None:
    """One session of separation at minimum, whatever the purge is set to: two
    periods sharing a session are an overlap, and the validator would refuse
    the preview the planner had just proposed."""
    response = _planner(SHIPPED_PURGE).plan(_request())

    positions = {session: index for index, session in enumerate(SESSIONS)}
    gaps = (
        positions[response.validation.start_date] - positions[response.training.end_date],
        positions[response.test.start_date] - positions[response.validation.end_date],
    )
    assert min(gaps) == max(SHIPPED_PURGE, ADJACENT_GAP)


def test_a_zero_purge_is_refused_before_any_window_is_planned() -> None:
    """A purge of zero no longer gives the periods the whole window: it is
    shorter than the label horizon, so no split is proposed at all."""
    with pytest.raises(InsufficientPurgeError) as rejection:
        _planner(NO_PURGE).plan(_request())

    details = rejection.value.details
    assert details[DETAIL_KEY_REASON] == PURGE_REASON_SHORTER_THAN_LABEL_HORIZON
    assert details[DETAIL_KEY_PURGE_TRADING_DAYS] == NO_PURGE
    assert details[DETAIL_KEY_LABEL_HORIZON_TRADING_DAYS] == LABEL_HORIZON_TRADING_DAYS
    assert (
        details[DETAIL_KEY_FORWARD_DAYS] + details[DETAIL_KEY_EXECUTION_DELAY_DAYS]
        == LABEL_HORIZON_TRADING_DAYS
    )


def test_a_zero_purge_is_not_a_configurable_setting() -> None:
    """The documented legality of zero is gone from the setting too: the field
    floors at the shortest horizon any version could ask for."""
    with pytest.raises(ValidationError):
        Settings(purge_trading_days=NO_PURGE)


def _first_friday_session() -> date:
    """A session the window holds whose next day is a weekend the window does
    not: the shape of the real report, where an end typed as 2022-12-31 was a
    Saturday inside a range whose coverage had already succeeded."""
    return next(session for session in SESSIONS if session.weekday() == FRIDAY)


def _custom_request(training_end: date, validation_end: date) -> PeriodSetRequest:
    return PeriodSetRequest(
        symbol=SYMBOL,
        timeframe=Timeframe.DAILY,
        start_date=SESSIONS[0],
        end_date=SESSIONS[-1],
        split_key=SPLIT_KEY_CUSTOM,
        training_end=training_end,
        validation_end=validation_end,
    )


def test_a_weekend_cut_inside_the_window_is_not_a_trading_session() -> None:
    """The two refusals are told apart: a date the exchange was shut is a date
    to move, not bars to fetch, so it says so and names the session to move
    to."""
    friday = _first_friday_session()
    saturday = friday + timedelta(days=DAY_AFTER)

    with pytest.raises(NonTradingDayError) as rejection:
        _planner(SHIPPED_PURGE).plan(_custom_request(saturday, SESSIONS[LATE_CUT_INDEX]))

    details = rejection.value.details
    assert details[DETAIL_KEY_REASON] == PERIOD_BOUND_REASON_NOT_A_SESSION
    assert details[DETAIL_KEY_BOUND] == PERIOD_BOUND_TRAINING_END
    assert details[DETAIL_KEY_NEAREST_SESSION] == str(friday)


def test_a_cut_past_the_last_session_is_outside_the_window() -> None:
    """No session to suggest, because the window never reached the date: a
    nearest_session here would read as a cut the caller could keep."""
    beyond = SESSIONS[-1] + timedelta(days=DAY_AFTER)

    with pytest.raises(NonTradingDayError) as rejection:
        _planner(SHIPPED_PURGE).plan(_custom_request(SESSIONS[EARLY_CUT_INDEX], beyond))

    details = rejection.value.details
    assert details[DETAIL_KEY_REASON] == PERIOD_BOUND_REASON_OUTSIDE_WINDOW
    assert DETAIL_KEY_NEAREST_SESSION not in details


def test_the_validation_bound_is_named_when_it_is_the_bad_one() -> None:
    """The bound is reported, not assumed: a message that always blamed the
    training end would send the person to the wrong field."""
    friday = _first_friday_session()
    late_friday = next(
        session
        for session in reversed(SESSIONS)
        if session.weekday() == FRIDAY and session > friday
    )
    saturday = late_friday + timedelta(days=DAY_AFTER)

    with pytest.raises(NonTradingDayError) as rejection:
        _planner(SHIPPED_PURGE).plan(_custom_request(SESSIONS[EARLY_CUT_INDEX], saturday))

    details = rejection.value.details
    assert details[DETAIL_KEY_BOUND] == PERIOD_BOUND_VALIDATION_END
    assert details[DETAIL_KEY_REASON] == PERIOD_BOUND_REASON_NOT_A_SESSION
    assert details[DETAIL_KEY_NEAREST_SESSION] == str(late_friday)


def test_the_suggested_session_is_a_real_session_on_or_before_the_cut() -> None:
    """Preceding, so accepting the suggestion for an end boundary never grows
    the window past the date the person typed."""
    saturday = _first_friday_session() + timedelta(days=DAY_AFTER)

    with pytest.raises(NonTradingDayError) as rejection:
        _planner(SHIPPED_PURGE).plan(_custom_request(saturday, SESSIONS[LATE_CUT_INDEX]))

    suggested = date.fromisoformat(rejection.value.details[DETAIL_KEY_NEAREST_SESSION])
    assert suggested in SESSIONS
    assert suggested <= saturday
