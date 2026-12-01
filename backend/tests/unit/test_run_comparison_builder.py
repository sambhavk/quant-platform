"""S-25.2 G-8: the Compare screen's two axes and two scales.

A unit case with curves of known, unequal length, because that is the whole
point of the ordinal axis and an end-to-end run cannot be made to produce
equity curves of chosen shapes.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.constants.simulation import (
    COMPARISON_ALIGN_DATE,
    COMPARISON_ALIGN_SESSION_ORDINAL,
    COMPARISON_NORMALIZE_INDEX_100,
    COMPARISON_NORMALIZE_NONE,
    FIRST_ORDINAL,
    INDEX_BASE,
)
from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.equity_point_row import EquityPointRow
from app.services.run_comparison_builder import RunComparisonBuilder

LONG_RUN_ID = 1
SHORT_RUN_ID = 2
FIRST_SESSION = date(2024, 1, 1)
LONG_VALUES = (100_000.0, 110_000.0, 121_000.0, 133_100.0)
SHORT_VALUES = (200_000.0, 180_000.0)
BENCHMARK_FACTOR = 0.5


def _curve(values: tuple[float, ...], offset_days: int = 0) -> tuple[EquityPointRow, ...]:
    return tuple(
        EquityPointRow(
            trade_date=FIRST_SESSION + timedelta(days=offset_days + index),
            portfolio_value=Decimal(str(value)),
            benchmark_value=Decimal(str(value * BENCHMARK_FACTOR)),
            cash=Decimal("0"),
            drawdown=0.0,
        )
        for index, value in enumerate(values)
    )


def _row(run_id: int) -> BacktestRunRow:
    return BacktestRunRow(
        run_group_id=uuid4(),
        strategy_version_id=1,
        period="test",
        start_date=FIRST_SESSION,
        end_date=FIRST_SESSION,
        starting_capital=Decimal("100000"),
        exchange_id=1,
        timeframe="1d",
        cost_model_key="india_equity",
        cost_model_config={},
        impact_model_key="fixed_fraction",
        position_sizer_key="fixed_capital_fraction",
        benchmark_policy_key="buy_and_hold",
        seed=1,
        id=run_id,
    )


@pytest.fixture
def builder() -> RunComparisonBuilder:
    return RunComparisonBuilder()


def _two_runs() -> tuple[list[BacktestRunRow], dict[int, tuple[EquityPointRow, ...]]]:
    return (
        [_row(LONG_RUN_ID), _row(SHORT_RUN_ID)],
        {LONG_RUN_ID: _curve(LONG_VALUES), SHORT_RUN_ID: _curve(SHORT_VALUES, offset_days=10)},
    )


def test_the_ordinal_axis_starts_both_runs_together(builder: RunComparisonBuilder) -> None:
    """Two runs ten days apart are laid on their own session ordinals, so the
    second one's first point is at ordinal one and not ten days in."""
    runs, curves = _two_runs()

    response = builder.build(
        runs, curves, COMPARISON_ALIGN_SESSION_ORDINAL, COMPARISON_NORMALIZE_NONE
    )

    assert response.aligned_ordinals == [1, 2, 3, 4]
    assert response.aligned_ordinals[0] == FIRST_ORDINAL
    assert response.aligned_dates == []
    assert response.series[str(LONG_RUN_ID)] == list(LONG_VALUES)
    assert response.series[str(SHORT_RUN_ID)][0] == SHORT_VALUES[0]


def test_a_shorter_run_is_null_past_its_end(builder: RunComparisonBuilder) -> None:
    """Not carried forward: a flat tail would read as a position still held
    rather than as a run that ended."""
    runs, curves = _two_runs()

    response = builder.build(
        runs, curves, COMPARISON_ALIGN_SESSION_ORDINAL, COMPARISON_NORMALIZE_NONE
    )

    short = response.series[str(SHORT_RUN_ID)]
    assert len(short) == len(LONG_VALUES)
    assert short[len(SHORT_VALUES) - 1] is not None
    assert short[len(SHORT_VALUES) :] == [None] * (len(LONG_VALUES) - len(SHORT_VALUES))


def test_every_curve_starts_at_one_hundred_on_its_own_first_session(
    builder: RunComparisonBuilder,
) -> None:
    runs, curves = _two_runs()

    response = builder.build(
        runs, curves, COMPARISON_ALIGN_SESSION_ORDINAL, COMPARISON_NORMALIZE_INDEX_100
    )

    for series in (*response.series.values(), *response.benchmark_series.values()):
        assert series[0] == pytest.approx(INDEX_BASE)
    assert response.series[str(SHORT_RUN_ID)][1] == pytest.approx(
        SHORT_VALUES[1] / SHORT_VALUES[0] * INDEX_BASE
    )


def test_the_date_axis_carries_a_finished_run_forward(builder: RunComparisonBuilder) -> None:
    """On absolute dates every series spans the union, so a run that has ended
    holds its last value and one that has not started yet is null."""
    runs, curves = _two_runs()

    response = builder.build(runs, curves, COMPARISON_ALIGN_DATE, COMPARISON_NORMALIZE_NONE)

    assert response.aligned_ordinals == []
    assert len(response.aligned_dates) == len(LONG_VALUES) + len(SHORT_VALUES)
    long_series = response.series[str(LONG_RUN_ID)]
    short_series = response.series[str(SHORT_RUN_ID)]
    assert long_series[-1] == LONG_VALUES[-1]
    assert short_series[0] is None
    assert len(long_series) == len(short_series) == len(response.aligned_dates)


def test_a_curve_that_starts_at_zero_is_left_unrebased(builder: RunComparisonBuilder) -> None:
    """Rebasing on zero is a division by zero, and rebasing on a later point
    would not be the curve's own first session."""
    runs = [_row(LONG_RUN_ID)]
    curves = {LONG_RUN_ID: _curve((0.0, 50.0, 100.0))}

    response = builder.build(
        runs, curves, COMPARISON_ALIGN_SESSION_ORDINAL, COMPARISON_NORMALIZE_INDEX_100
    )

    assert response.series[str(LONG_RUN_ID)] == [0.0, 50.0, 100.0]


def test_a_run_with_no_curve_is_all_nulls(builder: RunComparisonBuilder) -> None:
    runs = [_row(LONG_RUN_ID), _row(SHORT_RUN_ID)]
    curves = {LONG_RUN_ID: _curve(LONG_VALUES), SHORT_RUN_ID: ()}

    response = builder.build(
        runs, curves, COMPARISON_ALIGN_SESSION_ORDINAL, COMPARISON_NORMALIZE_INDEX_100
    )

    assert response.series[str(SHORT_RUN_ID)] == [None] * len(LONG_VALUES)


def test_a_single_point_curve_is_just_one_hundred(builder: RunComparisonBuilder) -> None:
    runs = [_row(LONG_RUN_ID)]
    curves = {LONG_RUN_ID: _curve((250_000.0,))}

    response = builder.build(
        runs, curves, COMPARISON_ALIGN_SESSION_ORDINAL, COMPARISON_NORMALIZE_INDEX_100
    )

    assert response.series[str(LONG_RUN_ID)] == [pytest.approx(INDEX_BASE)]
    assert response.aligned_ordinals == [FIRST_ORDINAL]
