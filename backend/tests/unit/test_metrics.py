"""Metric cases over analytically known series, plus the standard
portfolio-statistics equivalence that keeps earlier results comparable."""

from __future__ import annotations

import math
from datetime import date
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from app.constants.errors import ERR_SERIES_TOO_SHORT
from app.constants.metrics import METRIC_KEY_TRADE_COUNT, METRIC_UNIT_RATIO
from app.constants.simulation import PROMOTED_METRIC_KEYS, RISK_FREE_RATE
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.metrics.builtin_metrics import register_builtin_metrics
from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext
from app.domain.metrics.metric_registry import MetricRegistry
from app.domain.metrics.metrics_service import MetricsService
from app.domain.simulation.round_trip import RoundTrip
from app.domain.simulation.simulation_activity import SimulationActivity
from app.exceptions.insufficient_series_length_error import InsufficientSeriesLengthError
from app.exceptions.unknown_metric_error import UnknownMetricError

CALENDAR_SYMBOL = "^NSEI"
TRADING_DAYS_PER_YEAR = 252
STARTING_VALUE = 100.0
DAILY_GROWTH = 1.01
GROWTH_BAR_COUNT = 253
TRADE_COUNT = 7
TOLERANCE = 1e-9
EXACT_TOLERANCE = 1e-12
SORTINO_KEY = "sortino_ratio"
SORTINO_LABEL = "Sortino ratio"
SORTINO_DESCRIPTION = "Annualized excess return over the downside deviation alone."
RANDOM_SEED = 20241129
RANDOM_BAR_COUNT = 120
RANDOM_RETURN_SCALE = 0.02
TRADED_SYMBOL = "RELIANCE.NS"
DIRECTION_LONG = "long"


class SortinoRatioCalculator(MetricCalculator):
    """Registered only here, to show the service needs no edit for a metric it
    has never heard of."""

    @property
    def key(self) -> str:
        return SORTINO_KEY

    @property
    def label(self) -> str:
        return SORTINO_LABEL

    @property
    def description(self) -> str:
        return SORTINO_DESCRIPTION

    @property
    def unit(self) -> str:
        return METRIC_UNIT_RATIO

    @property
    def higher_is_better(self) -> bool:
        return True

    def compute(self, context: MetricContext) -> float:
        downside = context.daily_returns[context.daily_returns < 0.0]
        downside_deviation = float(downside.std()) if len(downside) > 1 else 0.0
        if downside_deviation == 0.0:
            return 0.0
        excess = float(context.daily_returns.mean()) - context.risk_free_rate
        return math.sqrt(context.trading_days_per_year) * excess / downside_deviation


@pytest.fixture
def exchange() -> NseExchangeAdapter:
    return NseExchangeAdapter(
        ExchangeSettings(
            calendar_source_symbol=CALENDAR_SYMBOL,
            benchmark_symbol=CALENDAR_SYMBOL,
            trading_days_per_year=TRADING_DAYS_PER_YEAR,
        )
    )


@pytest.fixture
def registry() -> MetricRegistry:
    registry = MetricRegistry()
    register_builtin_metrics(registry)
    return registry


@pytest.fixture
def service(registry: MetricRegistry, exchange: NseExchangeAdapter) -> MetricsService:
    return MetricsService(registry, exchange)


def constant_growth_series(bar_count: int) -> pd.Series:
    """Built by repeated multiplication so every daily return is bit-identical
    and the standard deviation is exactly zero."""
    values = [STARTING_VALUE]
    for _ in range(bar_count - 1):
        values.append(values[-1] * DAILY_GROWTH)
    return pd.Series(values)


def drawdown_and_recovery_series() -> pd.Series:
    return pd.Series([100.0, 110.0, 88.0, 95.0, 100.0])


def noisy_series() -> pd.Series:
    generator = np.random.default_rng(RANDOM_SEED)
    returns = generator.normal(0.0, RANDOM_RETURN_SCALE, RANDOM_BAR_COUNT)
    return pd.Series(STARTING_VALUE * np.cumprod(1.0 + returns))


def measured_activity() -> SimulationActivity:
    """A run that held throughout and closed one profitable trip, so every
    activity-derived metric is measurable on it."""
    return SimulationActivity(
        sessions_in_market=GROWTH_BAR_COUNT,
        total_sessions=GROWTH_BAR_COUNT,
        traded_notional=Decimal("200"),
        average_equity=Decimal("100"),
        round_trips=(
            RoundTrip(
                symbol=TRADED_SYMBOL,
                direction=DIRECTION_LONG,
                shares=1,
                entry_date=date(2024, 1, 2),
                exit_date=date(2024, 1, 10),
                entry_price=Decimal("100"),
                exit_price=Decimal("110"),
                cost_basis=Decimal("100"),
                gross_profit=Decimal("10"),
                costs=Decimal("1"),
                net_profit=Decimal("9"),
            ),
        ),
    )


def test_constant_growth_matches_analytic_values(service: MetricsService) -> None:
    metrics = service.compute(constant_growth_series(GROWTH_BAR_COUNT), TRADE_COUNT)

    expected_cumulative_return = DAILY_GROWTH ** (GROWTH_BAR_COUNT - 1) - 1
    assert metrics.cumulative_return == pytest.approx(expected_cumulative_return, abs=TOLERANCE)
    assert metrics.average_daily_return == pytest.approx(DAILY_GROWTH - 1, abs=TOLERANCE)
    assert metrics.std_daily_return == 0.0
    assert metrics.sharpe_ratio == 0.0
    assert metrics.maximum_drawdown == pytest.approx(0.0, abs=TOLERANCE)
    assert metrics.final_value == pytest.approx(
        STARTING_VALUE * DAILY_GROWTH ** (GROWTH_BAR_COUNT - 1), abs=TOLERANCE
    )
    assert metrics.trade_count == TRADE_COUNT


def test_full_recovery_series_reports_its_drawdown(service: MetricsService) -> None:
    metrics = service.compute(drawdown_and_recovery_series(), TRADE_COUNT)

    assert metrics.maximum_drawdown == pytest.approx(-0.2, abs=TOLERANCE)
    assert metrics.cumulative_return == pytest.approx(0.0, abs=TOLERANCE)


def test_single_bar_series_is_rejected(service: MetricsService) -> None:
    with pytest.raises(InsufficientSeriesLengthError) as raised:
        service.compute(pd.Series([STARTING_VALUE]), TRADE_COUNT)

    assert raised.value.error_code == ERR_SERIES_TOO_SHORT


def test_single_bar_drawdown_series_is_rejected(service: MetricsService) -> None:
    with pytest.raises(InsufficientSeriesLengthError) as raised:
        service.compute_drawdown_series(pd.Series([STARTING_VALUE]))

    assert raised.value.error_code == ERR_SERIES_TOO_SHORT


def test_metrics_match_the_standard_portfolio_statistics(service: MetricsService) -> None:
    """The four summary values, recomputed here in the standard form: the first
    return row dropped, ddof=1, rf=0 and sqrt(trading days) annualization."""
    values = noisy_series()
    daily_returns = (values / values.shift(1) - 1).iloc[1:]
    expected_cumulative_return = values.iloc[-1] / values.iloc[0] - 1
    expected_average_daily_return = daily_returns.mean()
    expected_std_daily_return = daily_returns.std()
    expected_sharpe_ratio = (
        math.sqrt(TRADING_DAYS_PER_YEAR) * expected_average_daily_return / expected_std_daily_return
    )

    metrics = service.compute(values, TRADE_COUNT)

    assert RISK_FREE_RATE == 0.0
    assert metrics.cumulative_return == pytest.approx(
        expected_cumulative_return, abs=EXACT_TOLERANCE
    )
    assert metrics.average_daily_return == pytest.approx(
        expected_average_daily_return, abs=EXACT_TOLERANCE
    )
    assert metrics.std_daily_return == pytest.approx(expected_std_daily_return, abs=EXACT_TOLERANCE)
    assert metrics.sharpe_ratio == pytest.approx(expected_sharpe_ratio, abs=EXACT_TOLERANCE)


def test_drawdown_series_follows_the_running_peak(service: MetricsService) -> None:
    drawdowns = service.compute_drawdown_series(drawdown_and_recovery_series())

    assert list(drawdowns) == pytest.approx(
        [0.0, 0.0, -0.2, -0.13636363636363635, -0.09090909090909094]
    )


def test_every_registered_metric_appears_in_values(
    service: MetricsService, registry: MetricRegistry
) -> None:
    metrics = service.compute(
        constant_growth_series(GROWTH_BAR_COUNT), TRADE_COUNT, measured_activity()
    )

    assert set(metrics.values) == {calculator.key for calculator in registry.all()}
    assert set(PROMOTED_METRIC_KEYS) | {METRIC_KEY_TRADE_COUNT} <= set(metrics.values)


def test_registered_calculator_reaches_the_metric_block_with_no_service_edit(
    registry: MetricRegistry, exchange: NseExchangeAdapter
) -> None:
    registry.register(SortinoRatioCalculator())
    service = MetricsService(registry, exchange)

    metrics = service.compute(noisy_series(), TRADE_COUNT)

    assert isinstance(metrics.values[SORTINO_KEY], float)
    assert registry.get(SORTINO_KEY).higher_is_better is True


def test_unknown_metric_key_is_a_handled_error(
    service: MetricsService, registry: MetricRegistry
) -> None:
    metrics = service.compute(drawdown_and_recovery_series(), TRADE_COUNT)

    with pytest.raises(UnknownMetricError):
        registry.get(SORTINO_KEY)
    with pytest.raises(UnknownMetricError):
        metrics.value_of(SORTINO_KEY)
