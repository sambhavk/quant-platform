"""S-25.2 G-4: the split preview at purge settings the API cannot be
configured with mid-test.

`purge_trading_days` is a setting, and zero is a legal value. With a literal
zero offset the three periods would touch, and the overlap check - which
compares dates inclusively - would refuse every preview the planner proposed.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.constants.periods import SPLIT_KEY_60_20_20
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.models.api.period_set_request import PeriodSetRequest
from app.services.null_bar_coverage import NullBarCoverage
from app.services.period_set_planner import PeriodSetPlanner
from app.services.trading_calendar_service import TradingCalendarService
from app.services.window_validator import WindowValidator
from tests.support.fake_bar_repository import FakeBarRepository
from tests.support.fake_price_source import FakePriceSourceRepository

EXCHANGE_KEY = "NSE"
SESSION_COUNT = 500
FIRST_SESSION = date(2020, 1, 1)
SYMBOL = "RELIANCE"
NO_PURGE = 0
ADJACENT_GAP = 1
SHIPPED_PURGE = 10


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


@pytest.mark.parametrize("purge_trading_days", [NO_PURGE, SHIPPED_PURGE])
def test_the_periods_never_touch(purge_trading_days: int) -> None:
    """One session of separation at minimum, whatever the purge is set to: two
    periods sharing a session are an overlap, and the validator would refuse
    the preview the planner had just proposed."""
    response = _planner(purge_trading_days).plan(_request())

    positions = {session: index for index, session in enumerate(SESSIONS)}
    gaps = (
        positions[response.validation.start_date] - positions[response.training.end_date],
        positions[response.test.start_date] - positions[response.validation.end_date],
    )
    assert min(gaps) == max(purge_trading_days, ADJACENT_GAP)


def test_a_zero_purge_gives_the_periods_the_whole_window() -> None:
    """With no purge gap to take out, the three counts add up to the window
    minus the two single sessions that keep the periods apart."""
    response = _planner(NO_PURGE).plan(_request())

    counted = (
        response.training.session_count
        + response.validation.session_count
        + response.test.session_count
    )
    assert counted == SESSION_COUNT
