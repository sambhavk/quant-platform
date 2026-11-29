"""Evaluate a rule tree over an indicator frame into a boolean series (S-6.9).

It holds no operator logic and no threshold knowledge: every leaf is resolved
through the operator registry, which is what keeps a new operator from
touching this file (S-24.10).
"""

from __future__ import annotations

from functools import reduce
from operator import and_, or_

import pandas as pd

from app.constants.strategies import BOOLEAN_AND, BOOLEAN_NOT
from app.domain.strategies.condition_operator_registry import ConditionOperatorRegistry
from app.exceptions.unknown_rule_column_error import UnknownRuleColumnError
from app.models.api.rule_node import BooleanNode, Condition, assert_within_limits


class RuleEvaluator:
    def __init__(self, operator_registry: ConditionOperatorRegistry) -> None:
        self._operator_registry = operator_registry

    def evaluate(self, node: Condition | BooleanNode, frame: pd.DataFrame) -> pd.Series:
        assert_within_limits(node)
        return self._evaluate_node(node, frame)

    def _evaluate_node(self, node: Condition | BooleanNode, frame: pd.DataFrame) -> pd.Series:
        if isinstance(node, Condition):
            return self._evaluate_condition(node, frame)
        return self._evaluate_boolean(node, frame)

    def _evaluate_condition(self, node: Condition, frame: pd.DataFrame) -> pd.Series:
        if node.column not in frame.columns:
            raise UnknownRuleColumnError(
                details={"column": node.column, "available_columns": list(frame.columns)}
            )
        operator = self._operator_registry.get(node.operator)
        return operator.apply(frame[node.column], node.threshold).fillna(False).astype(bool)

    def _evaluate_boolean(self, node: BooleanNode, frame: pd.DataFrame) -> pd.Series:
        evaluated = [self._evaluate_node(child, frame) for child in node.children]
        if node.operator == BOOLEAN_NOT:
            return ~evaluated[0]
        combine = and_ if node.operator == BOOLEAN_AND else or_
        return reduce(combine, evaluated)
