"""Exposure, turnover and hit rate over activity aggregates whose answers are
known by hand.

The absence cases carry as much weight as the arithmetic: a benchmark curve
and a run that closed nothing must leave the key out of the block, because a
zero there is a claim about the run rather than a missing measurement.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from app.constants.metrics import (
    METRIC_KEY_EXPOSURE,
    METRIC_KEY_HIT_RATE,
    METRIC_KEY_TURNOVER,
    METRIC_UNIT_MULTIPLE,
    METRIC_UNIT_PERCENT,
)
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.metrics.builtin_metrics import register_builtin_metrics
from app.domain.metrics.metric_registry import MetricRegistry
from app.domain.metrics.metrics_service import MetricsService
from app.domain.simulation.round_trip import RoundTrip
from app.domain.simulation.simulation_activity import SimulationActivity
from app.exceptions.unknown_metric_error import UnknownMetricError

CALENDAR_SYMBOL = "^NSEI"
TRADING_DAYS_PER_YEAR = 252
TRADED_SYMBOL = "RELIANCE.NS"
DIRECTION_LONG = "long"
DIRECTION_SHORT = "short"
TRADE_COUNT = 10
TOLERANCE = 1e-12
EQUITY_SERIES = (100.0, 104.0, 102.0, 108.0)
# Run 12: 125 sessions covered, 14 of them holding something.
RUN_12_SESSIONS_IN_MARKET = 14
RUN_12_TOTAL_SESSIONS = 125
RUN_12_EXPOSURE = 0.112
RUN_12_HIT_RATE = 0.4
RUN_12_NET_PROFITS = ("120.50", "-80.25", "45.00", "-15.75", "-200.00")
RUN_12_DIRECTIONS = (
    DIRECTION_SHORT,
    DIRECTION_SHORT,
    DIRECTION_LONG,
    DIRECTION_SHORT,
    DIRECTION_SHORT,
)


@pytest.fixture
def service() -> MetricsService:
    registry = MetricRegistry()
    register_builtin_metrics(registry)
    return MetricsService(
        registry,
        NseExchangeAdapter(
            ExchangeSettings(
                calendar_source_symbol=CALENDAR_SYMBOL,
                benchmark_symbol=CALENDAR_SYMBOL,
                trading_days_per_year=TRADING_DAYS_PER_YEAR,
            )
        ),
    )


def equity_series() -> pd.Series:
    return pd.Series(EQUITY_SERIES)


def round_trip(net_profit: str, direction: str = DIRECTION_LONG) -> RoundTrip:
    """Only net_profit and direction matter to the metrics under test, so the
    remaining fields are a single plausible fill pair."""
    return RoundTrip(
        symbol=TRADED_SYMBOL,
        direction=direction,
        shares=10,
        entry_date=date(2024, 1, 2),
        exit_date=date(2024, 1, 9),
        entry_price=Decimal("100"),
        exit_price=Decimal("101"),
        cost_basis=Decimal("1000"),
        gross_profit=Decimal(net_profit) + Decimal("5"),
        costs=Decimal("5"),
        net_profit=Decimal(net_profit),
    )


def activity(
    sessions_in_market: int = 2,
    total_sessions: int = 4,
    traded_notional: str = "0",
    average_equity: str = "100",
    round_trips: tuple[RoundTrip, ...] = (),
) -> SimulationActivity:
    return SimulationActivity(
        sessions_in_market=sessions_in_market,
        total_sessions=total_sessions,
        traded_notional=Decimal(traded_notional),
        average_equity=Decimal(average_equity),
        round_trips=round_trips,
    )


def run_12_activity() -> SimulationActivity:
    return activity(
        sessions_in_market=RUN_12_SESSIONS_IN_MARKET,
        total_sessions=RUN_12_TOTAL_SESSIONS,
        traded_notional="20000",
        average_equity="100000",
        round_trips=tuple(
            round_trip(net_profit, direction)
            for net_profit, direction in zip(RUN_12_NET_PROFITS, RUN_12_DIRECTIONS, strict=True)
        ),
    )


def test_exposure_is_the_share_of_sessions_holding_something(service: MetricsService) -> None:
    metrics = service.compute(equity_series(), TRADE_COUNT, activity(sessions_in_market=1))

    assert metrics.value_of(METRIC_KEY_EXPOSURE) == pytest.approx(0.25, abs=TOLERANCE)


def test_exposure_reproduces_run_12(service: MetricsService) -> None:
    """The one number that explained the run: 14 of 125 sessions held."""
    metrics = service.compute(equity_series(), TRADE_COUNT, run_12_activity())

    assert metrics.value_of(METRIC_KEY_EXPOSURE) == pytest.approx(RUN_12_EXPOSURE, abs=TOLERANCE)


def test_turnover_is_notional_over_mean_equity_with_both_legs_counted(
    service: MetricsService,
) -> None:
    """One position opened and closed once at full equity fills twice, so the
    documented definition reads 2x rather than 1x."""
    measured = activity(traded_notional="200", average_equity="100")

    metrics = service.compute(equity_series(), TRADE_COUNT, measured)

    assert metrics.value_of(METRIC_KEY_TURNOVER) == pytest.approx(2.0, abs=TOLERANCE)


def test_hit_rate_counts_net_winners_only(service: MetricsService) -> None:
    """A trip whose price move is positive but smaller than its charges is not
    a winner: the gross figure would read 1.0 here."""
    measured = activity(round_trips=(round_trip("-1.00"), round_trip("10.00")))

    metrics = service.compute(equity_series(), TRADE_COUNT, measured)

    assert metrics.value_of(METRIC_KEY_HIT_RATE) == pytest.approx(0.5, abs=TOLERANCE)


def test_hit_rate_reproduces_run_12(service: MetricsService) -> None:
    metrics = service.compute(equity_series(), TRADE_COUNT, run_12_activity())

    assert metrics.value_of(METRIC_KEY_HIT_RATE) == pytest.approx(RUN_12_HIT_RATE, abs=TOLERANCE)


def test_break_even_round_trip_is_not_a_winner(service: MetricsService) -> None:
    measured = activity(round_trips=(round_trip("0.00"), round_trip("10.00")))

    metrics = service.compute(equity_series(), TRADE_COUNT, measured)

    assert metrics.value_of(METRIC_KEY_HIT_RATE) == pytest.approx(0.5, abs=TOLERANCE)


def test_a_series_measured_without_activity_omits_the_activity_metrics(
    service: MetricsService,
) -> None:
    """The benchmark path: buy-and-hold is in the market by construction and
    closes nothing, so these read as absent rather than as a figure the user
    would compare against the strategy's."""
    metrics = service.compute(equity_series(), TRADE_COUNT)

    for metric_key in (METRIC_KEY_EXPOSURE, METRIC_KEY_TURNOVER, METRIC_KEY_HIT_RATE):
        assert metric_key not in metrics.values
        with pytest.raises(UnknownMetricError):
            metrics.value_of(metric_key)


def test_a_run_that_closed_nothing_has_no_hit_rate(service: MetricsService) -> None:
    metrics = service.compute(equity_series(), TRADE_COUNT, activity(traded_notional="100"))

    assert METRIC_KEY_HIT_RATE not in metrics.values
    assert METRIC_KEY_EXPOSURE in metrics.values
    assert METRIC_KEY_TURNOVER in metrics.values


def test_a_run_with_no_equity_has_no_turnover(service: MetricsService) -> None:
    metrics = service.compute(equity_series(), TRADE_COUNT, activity(average_equity="0"))

    assert METRIC_KEY_TURNOVER not in metrics.values


def test_the_catalog_states_how_each_new_metric_is_read() -> None:
    """T6 renders the unit and the definition from the catalog, so neither may
    be empty and the turnover copy has to say it is not annualized."""
    registry = MetricRegistry()
    register_builtin_metrics(registry)

    assert registry.get(METRIC_KEY_EXPOSURE).unit == METRIC_UNIT_PERCENT
    assert registry.get(METRIC_KEY_HIT_RATE).unit == METRIC_UNIT_PERCENT
    assert registry.get(METRIC_KEY_TURNOVER).unit == METRIC_UNIT_MULTIPLE
    assert "not annualised" in registry.get(METRIC_KEY_TURNOVER).description.lower()
    assert all(calculator.description for calculator in registry.all())
