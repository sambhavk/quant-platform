"""S-6.7 over synthetic monotone and sine price series, where the right
answer is known by construction."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.constants.labeling import LABEL_CASH, LABEL_LONG, LABEL_SHORT
from app.constants.learners import (
    DEFAULT_BUY_QUANTILE,
    DEFAULT_FORWARD_DAYS,
    DEFAULT_SELL_QUANTILE,
    MINIMUM_TRAINING_ROWS,
    ROUND_TRIP_TRADE_COUNT,
)
from app.domain.labeling.builtin_label_builders import register_builtin_label_builders
from app.domain.labeling.daily_return_reward_builder import DailyReturnRewardBuilder
from app.domain.labeling.forward_return_label_builder import ForwardReturnLabelBuilder
from app.domain.labeling.label_builder_registry import LabelBuilderRegistry
from app.domain.labeling.quantile_discretizer import QuantileDiscretizer
from app.exceptions.degenerate_label_error import DegenerateLabelError
from app.exceptions.unfitted_discretizer_error import UnfittedDiscretizerError
from app.exceptions.unknown_label_builder_error import UnknownLabelBuilderError

BAR_COUNT = 300
NO_IMPACT = 0.0
# 0.02 makes the round-trip floor (0.04) bind above the 67th percentile of the
# sine series (0.037) while all three classes survive; 0.05 wipes the long and
# short classes out entirely, which is the degenerate case below.
BINDING_IMPACT = 0.02
PROHIBITIVE_IMPACT = 0.05
EXECUTION_DELAY_DAYS = 1
BIN_COUNT = 10
SEED = 42


def _index(count: int = BAR_COUNT) -> pd.DatetimeIndex:
    return pd.bdate_range("2020-01-01", periods=count)


@pytest.fixture
def sine_prices() -> pd.Series:
    steps = np.linspace(0, 8 * np.pi, BAR_COUNT)
    return pd.Series(100.0 + 10.0 * np.sin(steps), index=_index(), name="SINE")


@pytest.fixture
def monotone_prices() -> pd.Series:
    return pd.Series(100.0 + 0.5 * np.arange(BAR_COUNT, dtype=float), index=_index(), name="UP")


def test_forward_return_is_measured_from_one_bar_after_the_signal(
    sine_prices: pd.Series,
) -> None:
    """AC-lbl-1. A signal read from today's close can only be entered
    tomorrow, so the label must measure the move the strategy could have
    taken, not the one starting today (R-13)."""
    builder = ForwardReturnLabelBuilder(forward_days=DEFAULT_FORWARD_DAYS)

    result = builder.build(sine_prices, NO_IMPACT)

    position = sine_prices.index.get_loc(result.labels.index[0])
    entry = sine_prices.iloc[position + EXECUTION_DELAY_DAYS]
    exit_price = sine_prices.iloc[position + EXECUTION_DELAY_DAYS + DEFAULT_FORWARD_DAYS]
    first_return = exit_price / entry - 1
    expected_label = (
        LABEL_LONG
        if first_return >= result.buy_threshold
        else LABEL_SHORT
        if first_return <= result.sell_threshold
        else LABEL_CASH
    )

    assert result.dropped_rows == DEFAULT_FORWARD_DAYS + EXECUTION_DELAY_DAYS
    assert result.labels.iloc[0] == expected_label
    assert result.labels.index[-1] == sine_prices.index[-(DEFAULT_FORWARD_DAYS + 2)]


def test_labels_use_all_three_classes_on_a_cyclical_series(sine_prices: pd.Series) -> None:
    builder = ForwardReturnLabelBuilder()

    result = builder.build(sine_prices, NO_IMPACT)

    assert set(result.labels.unique()) == {LABEL_SHORT, LABEL_CASH, LABEL_LONG}
    assert result.buy_threshold > 0 > result.sell_threshold


def test_quantiles_set_the_thresholds_when_costs_are_zero(sine_prices: pd.Series) -> None:
    builder = ForwardReturnLabelBuilder()

    result = builder.build(sine_prices, NO_IMPACT)

    forward = (
        sine_prices.shift(-(EXECUTION_DELAY_DAYS + DEFAULT_FORWARD_DAYS))
        / sine_prices.shift(-EXECUTION_DELAY_DAYS)
        - 1
    ).dropna()
    assert result.buy_threshold == pytest.approx(float(forward.quantile(DEFAULT_BUY_QUANTILE)))
    assert result.sell_threshold == pytest.approx(float(forward.quantile(DEFAULT_SELL_QUANTILE)))


def test_the_cost_floor_raises_the_buy_threshold_when_impact_binds(
    sine_prices: pd.Series,
) -> None:
    """The floor is the point of the rule: a move that cannot pay for a round
    trip is not a buy, whatever the quantile says."""
    builder = ForwardReturnLabelBuilder()

    free = builder.build(sine_prices, NO_IMPACT)
    with_floor = builder.build(sine_prices, BINDING_IMPACT)

    assert with_floor.buy_threshold == pytest.approx(ROUND_TRIP_TRADE_COUNT * BINDING_IMPACT)
    assert with_floor.buy_threshold > free.buy_threshold
    assert (with_floor.labels == LABEL_LONG).sum() < (free.labels == LABEL_LONG).sum()


def test_a_prohibitive_cost_floor_leaves_no_tradable_label(sine_prices: pd.Series) -> None:
    """Every move inside the floor is cash, so the window has one class and is
    rejected rather than training a model that can only hold cash."""
    builder = ForwardReturnLabelBuilder()

    with pytest.raises(DegenerateLabelError) as raised:
        builder.build(sine_prices, PROHIBITIVE_IMPACT)

    assert raised.value.details["missing_labels"] == [LABEL_SHORT, LABEL_LONG]


def test_a_monotone_series_has_no_sell_class_and_is_rejected(
    monotone_prices: pd.Series,
) -> None:
    """A window that can only produce two classes trains a model that cannot
    sell, and nothing downstream would say so."""
    builder = ForwardReturnLabelBuilder()

    with pytest.raises(DegenerateLabelError) as raised:
        builder.build(monotone_prices, NO_IMPACT)

    assert raised.value.error_code == "ERR_DEGENERATE_LABELS"
    assert LABEL_SHORT in raised.value.details["missing_labels"]


def test_too_few_usable_rows_is_rejected() -> None:
    short_series = pd.Series(
        100.0 + np.arange(MINIMUM_TRAINING_ROWS, dtype=float), index=_index(MINIMUM_TRAINING_ROWS)
    )
    builder = ForwardReturnLabelBuilder()

    with pytest.raises(DegenerateLabelError) as raised:
        builder.build(short_series, NO_IMPACT)

    assert raised.value.details["minimum_training_rows"] == MINIMUM_TRAINING_ROWS


def test_reward_builder_returns_one_delayed_daily_return_per_bar(
    sine_prices: pd.Series,
) -> None:
    builder = DailyReturnRewardBuilder()

    result = builder.build(sine_prices, BINDING_IMPACT)

    assert builder.label_kind == "reward"
    assert result.buy_threshold == 0.0
    assert result.sell_threshold == 0.0
    assert len(result.labels) == BAR_COUNT - 2
    delayed = sine_prices.shift(-EXECUTION_DELAY_DAYS)
    expected = (delayed.shift(-1) / delayed - 1).dropna()
    pd.testing.assert_series_equal(result.labels, expected)


def test_discretizer_fits_on_training_rows_and_applies_the_same_edges(
    sine_prices: pd.Series,
) -> None:
    """Refitting on the evaluation slice would let that slice choose its own
    bin boundaries, which is look-ahead by another route."""
    frame = pd.DataFrame({"a": sine_prices.to_numpy(), "b": np.arange(BAR_COUNT, dtype=float)})
    training = frame.iloc[:200]
    evaluation = frame.iloc[200:]
    discretizer = QuantileDiscretizer(bin_count=BIN_COUNT)

    discretizer.fit(training)
    training_states = discretizer.transform(training)
    evaluation_states = discretizer.transform(evaluation)

    assert discretizer.state_count == BIN_COUNT**2
    assert training_states.between(0, discretizer.state_count - 1).all()
    assert evaluation_states.between(0, discretizer.state_count - 1).all()
    assert evaluation_states.index.equals(evaluation.index)


def test_out_of_range_evaluation_values_clip_into_the_end_bins() -> None:
    training = pd.DataFrame({"a": np.arange(100, dtype=float)})
    beyond = pd.DataFrame({"a": [-500.0, 500.0]})
    discretizer = QuantileDiscretizer(bin_count=BIN_COUNT)
    discretizer.fit(training)

    states = discretizer.transform(beyond)

    assert states.tolist() == [0, BIN_COUNT - 1]


def test_transform_before_fit_is_rejected() -> None:
    discretizer = QuantileDiscretizer()

    with pytest.raises(UnfittedDiscretizerError) as raised:
        discretizer.transform(pd.DataFrame({"a": [1.0]}))

    assert raised.value.error_code == "ERR_DISCRETIZER_NOT_FITTED"


def test_a_missing_fitted_column_is_rejected() -> None:
    discretizer = QuantileDiscretizer()
    discretizer.fit(pd.DataFrame({"a": np.arange(100, dtype=float)}))

    with pytest.raises(UnfittedDiscretizerError) as raised:
        discretizer.transform(pd.DataFrame({"b": [1.0]}))

    assert raised.value.details["missing_columns"] == ["a"]


def test_registry_holds_both_builders_and_rejects_an_unknown_key() -> None:
    registry = LabelBuilderRegistry()
    register_builtin_label_builders(registry)

    assert {builder.key for builder in registry.all()} == {
        "forward_return_quantile",
        "daily_return_reward",
    }
    with pytest.raises(UnknownLabelBuilderError):
        registry.get("triple_barrier")
