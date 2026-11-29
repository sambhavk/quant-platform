"""Rule-tree limits, operator keys and position states (S-6.9).

The limits are the compute guard of S-14: a rule tree is user input, and
without a depth and a node cap a crafted config could ask for unbounded work.
"""

from __future__ import annotations

from typing import Final

MAX_RULE_DEPTH: Final = 6
MAX_RULE_NODES: Final = 40

NODE_TYPE_CONDITION: Final = "condition"
NODE_TYPE_BOOLEAN: Final = "boolean"

BOOLEAN_AND: Final = "and"
BOOLEAN_OR: Final = "or"
BOOLEAN_NOT: Final = "not"
BOOLEAN_OPERATORS: Final[tuple[str, ...]] = (BOOLEAN_AND, BOOLEAN_OR, BOOLEAN_NOT)
NOT_CHILD_COUNT: Final = 1

OPERATOR_KEY_GREATER_THAN: Final = "gt"
OPERATOR_KEY_GREATER_THAN_OR_EQUAL: Final = "gte"
OPERATOR_KEY_LESS_THAN: Final = "lt"
OPERATOR_KEY_LESS_THAN_OR_EQUAL: Final = "lte"
OPERATOR_KEY_CROSSES_ABOVE: Final = "crosses_above"
OPERATOR_KEY_CROSSES_BELOW: Final = "crosses_below"

POSITION_LONG: Final = 1
POSITION_CASH: Final = 0
POSITION_SHORT: Final = -1

STRATEGY_KIND_MANUAL: Final = "manual"
STRATEGY_KIND_ML: Final = "ml"

PREVIOUS_BAR_SHIFT: Final = 1
MINIMUM_CONFIDENCE_DEFAULT: Final = 0.0
