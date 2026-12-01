"""S-6.5 build_indicator_frame against a seeded database: the warmup is taken
in trading days from the stored calendar, so only a real calendar can prove
the slice is both complete and free of look-ahead (AC-leak-2)."""

from __future__ import annotations

import math

import pytest

from app.constants.indicators import (
    BOLLINGER_WINDOW_DEFAULT,
    INDICATOR_KEY_BOLLINGER_PERCENT_B,
    INDICATOR_KEY_MACD_HISTOGRAM,
    INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
    MACD_SIGNAL_SPAN_DEFAULT,
    MACD_SLOW_SPAN_DEFAULT,
    MINIMUM_WARMUP_BARS,
    SPAN_WARMUP_MULTIPLIER,
)
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.indicators.builtin_indicators import register_builtin_indicators
from app.domain.indicators.indicator_registry import IndicatorRegistry
from app.exceptions.insufficient_warmup_error import InsufficientWarmupError
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.repositories.postgres_daily_bar_repository import PostgresDailyBarRepository
from app.services.indicator_service import IndicatorService
from app.services.null_bar_coverage import NullBarCoverage
from app.services.trading_calendar_service import TradingCalendarService
from tests.support.fake_price_source import FakePriceSourceRepository
from tests.support.session_seeding import seed_sessions

pytestmark = pytest.mark.integration

SYMBOL = "RELIANCE"
BAR_COUNT = 300
EVALUATION_START_INDEX = 200
WARMUP_SAFETY_MULTIPLIER = 1.5
EXPECTED_INDICATOR_COUNT = 7


@pytest.fixture
def registry() -> IndicatorRegistry:
    registry = IndicatorRegistry()
    register_builtin_indicators(registry)
    return registry


@pytest.fixture
def service(
    bar_repository: PostgresDailyBarRepository,
    exchange_adapter: NseExchangeAdapter,
    registry: IndicatorRegistry,
) -> IndicatorService:
    calendar_service = TradingCalendarService(
        bar_repository, FakePriceSourceRepository({}), exchange_adapter
    )
    return IndicatorService(
        bar_repository, registry, calendar_service, WARMUP_SAFETY_MULTIPLIER, NullBarCoverage()
    )


def test_the_registry_holds_every_built_in_indicator(registry: IndicatorRegistry) -> None:
    """AC-ind-1's registry half; the catalog endpoint half is a router case."""
    assert len(registry.all()) == EXPECTED_INDICATOR_COUNT
    bollinger = registry.get(INDICATOR_KEY_BOLLINGER_PERCENT_B)
    window = next(spec for spec in bollinger.parameters if spec.name == "window")
    assert window.default == BOLLINGER_WINDOW_DEFAULT
    assert (window.minimum, window.maximum) == (2, 250)


def test_warmup_is_the_longest_lookback_padded(
    service: IndicatorService, registry: IndicatorRegistry
) -> None:
    """MACD's fast span declares no contribution, so the warmup is twice the
    slow span plus twice the signal span and not three spans' worth."""
    macd = ResolvedIndicatorSpec(
        indicator_key=INDICATOR_KEY_MACD_HISTOGRAM, column_name="macd", resolved={}
    )
    expected_raw = SPAN_WARMUP_MULTIPLIER * (MACD_SLOW_SPAN_DEFAULT + MACD_SIGNAL_SPAN_DEFAULT)

    assert registry.get(INDICATOR_KEY_MACD_HISTOGRAM).warmup_bars({}) == expected_raw
    assert service.warmup_bars((macd,)) == math.ceil(WARMUP_SAFETY_MULTIPLIER * expected_raw)


def test_no_spec_still_takes_the_minimum_warmup(service: IndicatorService) -> None:
    assert service.warmup_bars(()) == MINIMUM_WARMUP_BARS


def test_the_frame_starts_at_the_requested_date_with_no_null(
    service: IndicatorService,
    bar_repository: PostgresDailyBarRepository,
    seeded_symbol: int,
) -> None:
    """AC-leak-2."""
    _, sessions = seed_sessions(bar_repository, seeded_symbol, BAR_COUNT)
    start_date = sessions[EVALUATION_START_INDEX]
    end_date = sessions[-1]
    specs = (
        ResolvedIndicatorSpec(
            indicator_key=INDICATOR_KEY_BOLLINGER_PERCENT_B,
            column_name="bollinger",
            resolved={"window": 20, "num_std": 2.0},
        ),
        ResolvedIndicatorSpec(
            indicator_key=INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
            column_name="sma_ratio",
            resolved={"window": 50},
        ),
    )

    frame = service.build_indicator_frame(SYMBOL, start_date, end_date, specs)

    assert frame.index[0].date() == start_date
    assert frame.index[-1].date() == end_date
    assert list(frame.columns) == ["bollinger", "sma_ratio"]
    assert frame.notna().all().all()


def test_a_window_too_close_to_the_first_session_is_refused(
    service: IndicatorService,
    bar_repository: PostgresDailyBarRepository,
    seeded_symbol: int,
) -> None:
    """The alternative - quietly starting the evaluation later - would hand
    back a shorter training set than the user asked for."""
    _, sessions = seed_sessions(bar_repository, seeded_symbol, BAR_COUNT)
    specs = (
        ResolvedIndicatorSpec(
            indicator_key=INDICATOR_KEY_SIMPLE_MOVING_AVERAGE_RATIO,
            column_name="sma_ratio",
            resolved={"window": 200},
        ),
    )

    with pytest.raises(InsufficientWarmupError) as raised:
        service.build_indicator_frame(SYMBOL, sessions[5], sessions[-1], specs)

    assert raised.value.error_code == "ERR_INSUFFICIENT_WARMUP"
    assert raised.value.details["warmup_bars"] == 300
