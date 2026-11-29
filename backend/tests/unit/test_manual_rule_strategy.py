"""S-6.9 over handcrafted indicator frames with a known crossing pattern, so
every operator and every state transition is checked against a series whose
right answer is obvious by inspection."""

from __future__ import annotations

import pandas as pd
import pytest

from app.constants.strategies import (
    MAX_RULE_DEPTH,
    OPERATOR_KEY_CROSSES_ABOVE,
    OPERATOR_KEY_CROSSES_BELOW,
    OPERATOR_KEY_GREATER_THAN,
    OPERATOR_KEY_GREATER_THAN_OR_EQUAL,
    OPERATOR_KEY_LESS_THAN,
    OPERATOR_KEY_LESS_THAN_OR_EQUAL,
    POSITION_CASH,
    POSITION_LONG,
    POSITION_SHORT,
)
from app.domain.strategies.builtin_operators import register_builtin_operators
from app.domain.strategies.condition_operator_registry import ConditionOperatorRegistry
from app.domain.strategies.manual_rule_strategy import ManualRuleStrategy
from app.domain.strategies.rule_evaluator import RuleEvaluator
from app.exceptions.rule_depth_exceeded_error import RuleDepthExceededError
from app.exceptions.short_not_allowed_error import ShortNotAllowedError
from app.exceptions.unknown_rule_column_error import UnknownRuleColumnError
from app.exceptions.unknown_rule_operator_error import UnknownRuleOperatorError
from app.models.api.manual_rule_config import ManualRuleConfig
from app.models.api.rule_node import BooleanNode, Condition

BOLLINGER = "bollinger"
EXPECTED_OPERATOR_COUNT = 6


@pytest.fixture
def registry() -> ConditionOperatorRegistry:
    registry = ConditionOperatorRegistry()
    register_builtin_operators(registry)
    return registry


@pytest.fixture
def evaluator(registry: ConditionOperatorRegistry) -> RuleEvaluator:
    return RuleEvaluator(registry)


def _frame(values: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {BOLLINGER: values}, index=pd.bdate_range("2024-01-01", periods=len(values))
    )


def _condition(operator: str, threshold: float, column: str = BOLLINGER) -> Condition:
    return Condition(column=column, operator=operator, threshold=threshold)


def test_every_built_in_operator_is_registered(registry: ConditionOperatorRegistry) -> None:
    assert len(registry.all()) == EXPECTED_OPERATOR_COUNT
    assert registry.keys() == {
        OPERATOR_KEY_GREATER_THAN,
        OPERATOR_KEY_GREATER_THAN_OR_EQUAL,
        OPERATOR_KEY_LESS_THAN,
        OPERATOR_KEY_LESS_THAN_OR_EQUAL,
        OPERATOR_KEY_CROSSES_ABOVE,
        OPERATOR_KEY_CROSSES_BELOW,
    }


@pytest.mark.parametrize(
    ("operator", "threshold", "expected"),
    [
        (OPERATOR_KEY_GREATER_THAN, 0.0, [False, False, True]),
        (OPERATOR_KEY_GREATER_THAN_OR_EQUAL, 0.0, [False, True, True]),
        (OPERATOR_KEY_LESS_THAN, 0.0, [True, False, False]),
        (OPERATOR_KEY_LESS_THAN_OR_EQUAL, 0.0, [True, True, False]),
    ],
)
def test_comparison_operators(
    evaluator: RuleEvaluator, operator: str, threshold: float, expected: list[bool]
) -> None:
    result = evaluator.evaluate(_condition(operator, threshold), _frame([-1.0, 0.0, 1.0]))

    assert result.tolist() == expected


def test_crossing_operators_fire_only_on_the_crossing_bar(evaluator: RuleEvaluator) -> None:
    """A level test fires on every bar above the line; a crossing fires once.
    The first bar can never be a crossing, because there is no previous bar
    inside the frame - and the frame includes the warmup, so no evaluation bar
    loses its predecessor."""
    frame = _frame([-2.0, -0.5, 0.5, 0.5, -0.5])

    above = evaluator.evaluate(_condition(OPERATOR_KEY_CROSSES_ABOVE, 0.0), frame)
    below = evaluator.evaluate(_condition(OPERATOR_KEY_CROSSES_BELOW, 0.0), frame)

    assert above.tolist() == [False, False, True, False, False]
    assert below.tolist() == [False, False, False, False, True]


def test_boolean_nodes_combine_conditions(evaluator: RuleEvaluator) -> None:
    frame = _frame([-2.0, 0.0, 2.0])
    both = BooleanNode(
        operator="and",
        children=[
            _condition(OPERATOR_KEY_GREATER_THAN_OR_EQUAL, 0.0),
            _condition(OPERATOR_KEY_LESS_THAN, 2.0),
        ],
    )
    either = BooleanNode(
        operator="or",
        children=[
            _condition(OPERATOR_KEY_LESS_THAN, -1.0),
            _condition(OPERATOR_KEY_GREATER_THAN, 1.0),
        ],
    )
    negated = BooleanNode(operator="not", children=[_condition(OPERATOR_KEY_GREATER_THAN, 0.0)])

    assert evaluator.evaluate(both, frame).tolist() == [False, True, False]
    assert evaluator.evaluate(either, frame).tolist() == [True, False, True]
    assert evaluator.evaluate(negated, frame).tolist() == [True, True, False]


def test_a_condition_naming_an_absent_column_is_rejected(evaluator: RuleEvaluator) -> None:
    """AC-manual-3."""
    with pytest.raises(UnknownRuleColumnError) as raised:
        evaluator.evaluate(_condition(OPERATOR_KEY_GREATER_THAN, 0.0, column="rsi"), _frame([1.0]))

    assert raised.value.error_code == "ERR_UNKNOWN_RULE_COLUMN"
    assert raised.value.details["column"] == "rsi"
    assert raised.value.details["available_columns"] == [BOLLINGER]


def test_an_unregistered_operator_is_rejected(evaluator: RuleEvaluator) -> None:
    with pytest.raises(UnknownRuleOperatorError) as raised:
        evaluator.evaluate(_condition("within_band", 0.0), _frame([1.0]))

    assert raised.value.details["operator"] == "within_band"


def test_a_tree_deeper_than_the_limit_is_rejected(evaluator: RuleEvaluator) -> None:
    """AC-manual-4's unit half: the limit is a compute guard, so it is checked
    before any column is touched."""
    node: Condition | BooleanNode = _condition(OPERATOR_KEY_GREATER_THAN, 0.0)
    for _ in range(MAX_RULE_DEPTH):
        node = BooleanNode(operator="and", children=[node])

    with pytest.raises(RuleDepthExceededError) as raised:
        evaluator.evaluate(node, _frame([1.0]))

    assert raised.value.error_code == "ERR_RULE_TOO_DEEP"
    assert raised.value.details["depth"] == MAX_RULE_DEPTH + 1


def test_position_is_held_from_entry_until_exit(evaluator: RuleEvaluator) -> None:
    """AC-manual-1: entry on the bar the band is crossed from below, held
    until the mean is crossed from below, flat afterwards."""
    values = [-0.5, -1.5, -0.5, 0.5, 1.0, 0.5]
    config = ManualRuleConfig(
        indicators=(),
        long_entry=_condition(OPERATOR_KEY_CROSSES_BELOW, -1.0),
        exit_rule=_condition(OPERATOR_KEY_CROSSES_ABOVE, 0.0),
    )
    strategy = ManualRuleStrategy(config, evaluator)
    frame = _frame(values)

    positions = strategy.target_positions(frame, frame[BOLLINGER])

    assert positions.tolist() == [
        POSITION_CASH,
        POSITION_LONG,
        POSITION_LONG,
        POSITION_CASH,
        POSITION_CASH,
        POSITION_CASH,
    ]
    assert positions.index.equals(frame.index)


def test_a_short_entry_takes_the_short_side_when_allowed(evaluator: RuleEvaluator) -> None:
    config = ManualRuleConfig(
        indicators=(),
        long_entry=_condition(OPERATOR_KEY_CROSSES_BELOW, -1.0),
        short_entry=_condition(OPERATOR_KEY_CROSSES_ABOVE, 1.0),
        allow_short=True,
    )
    strategy = ManualRuleStrategy(config, evaluator)
    frame = _frame([0.0, 1.5, 1.2])

    positions = strategy.target_positions(frame, frame[BOLLINGER])

    assert positions.tolist() == [POSITION_CASH, POSITION_SHORT, POSITION_SHORT]


def test_a_short_entry_without_allow_short_is_refused_at_construction(
    evaluator: RuleEvaluator,
) -> None:
    """Refused when the strategy is built, not silently ignored per bar: a
    rule the user wrote must not quietly do nothing (R-15)."""
    config = ManualRuleConfig(
        indicators=(),
        long_entry=_condition(OPERATOR_KEY_GREATER_THAN, 0.0),
        short_entry=_condition(OPERATOR_KEY_LESS_THAN, 0.0),
        allow_short=False,
    )

    with pytest.raises(ShortNotAllowedError) as raised:
        ManualRuleStrategy(config, evaluator)

    assert raised.value.error_code == "ERR_SHORT_NOT_ALLOWED"


def test_both_entries_on_one_bar_leave_the_position_unchanged(
    evaluator: RuleEvaluator,
) -> None:
    """A bar that is both a buy and a sell signal is not a decision."""
    config = ManualRuleConfig(
        indicators=(),
        long_entry=_condition(OPERATOR_KEY_GREATER_THAN, -99.0),
        short_entry=_condition(OPERATOR_KEY_LESS_THAN, 99.0),
        allow_short=True,
    )
    strategy = ManualRuleStrategy(config, evaluator)
    frame = _frame([0.0, 1.0, 2.0])

    assert strategy.target_positions(frame, frame[BOLLINGER]).tolist() == [POSITION_CASH] * 3


def test_a_long_position_exits_on_a_short_signal_rather_than_reversing(
    evaluator: RuleEvaluator,
) -> None:
    config = ManualRuleConfig(
        indicators=(),
        long_entry=_condition(OPERATOR_KEY_CROSSES_BELOW, -1.0),
        short_entry=_condition(OPERATOR_KEY_CROSSES_ABOVE, 1.0),
        allow_short=True,
    )
    strategy = ManualRuleStrategy(config, evaluator)
    frame = _frame([-0.5, -1.5, 0.0, 1.5])

    positions = strategy.target_positions(frame, frame[BOLLINGER])

    assert positions.tolist() == [
        POSITION_CASH,
        POSITION_LONG,
        POSITION_LONG,
        POSITION_CASH,
    ]
