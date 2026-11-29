"""The single call site that populates ConditionOperatorRegistry (S-24.10)."""

from __future__ import annotations

from app.domain.strategies.condition_operator_registry import ConditionOperatorRegistry
from app.domain.strategies.operators.crosses_above_operator import CrossesAboveOperator
from app.domain.strategies.operators.crosses_below_operator import CrossesBelowOperator
from app.domain.strategies.operators.greater_than_operator import GreaterThanOperator
from app.domain.strategies.operators.greater_than_or_equal_operator import (
    GreaterThanOrEqualOperator,
)
from app.domain.strategies.operators.less_than_operator import LessThanOperator
from app.domain.strategies.operators.less_than_or_equal_operator import (
    LessThanOrEqualOperator,
)


def register_builtin_operators(registry: ConditionOperatorRegistry) -> None:
    registry.register(GreaterThanOperator())
    registry.register(GreaterThanOrEqualOperator())
    registry.register(LessThanOperator())
    registry.register(LessThanOrEqualOperator())
    registry.register(CrossesAboveOperator())
    registry.register(CrossesBelowOperator())
