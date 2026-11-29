"""ConditionOperatorRegistry (S-24.10). The rule builder's operator dropdown
is generated from this registry, so the UI never holds the operator list."""

from __future__ import annotations

from app.domain.strategies.condition_operator import ConditionOperator
from app.exceptions.unknown_rule_operator_error import UnknownRuleOperatorError


class ConditionOperatorRegistry:
    def __init__(self) -> None:
        self._operators: dict[str, ConditionOperator] = {}

    def register(self, operator: ConditionOperator) -> None:
        self._operators[operator.key] = operator

    def get(self, key: str) -> ConditionOperator:
        try:
            return self._operators[key]
        except KeyError:
            raise UnknownRuleOperatorError(details={"operator": key}) from None

    def all(self) -> tuple[ConditionOperator, ...]:
        return tuple(self._operators.values())

    def keys(self) -> frozenset[str]:
        """The request model validates `operator` against this set rather than
        a Literal union, so adding an operator needs no model change."""
        return frozenset(self._operators)


CONDITION_OPERATOR_REGISTRY = ConditionOperatorRegistry()
