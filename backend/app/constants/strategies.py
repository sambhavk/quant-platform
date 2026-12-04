"""Rule-tree limits, operator keys and position states.

The limits are a compute guard: a rule tree is user input, and
without a depth and a node cap a crafted config could ask for unbounded work.
"""

from __future__ import annotations

from typing import Final

# The field names a strategy config document uses for its indicator list. Both
# the version assembler and the repository that writes the pin rows read them,
# so neither spells one inline.
CONFIG_FIELD_INDICATORS: Final = "indicators"
CONFIG_FIELD_INDICATOR_CONFIG_ID: Final = "indicator_config_id"
CONFIG_FIELD_COLUMN_NAME: Final = "column_name"
# The learner an ML config names. Read out of the stored config by the
# Strategies list, which has to print the learner before anything is fitted.
CONFIG_FIELD_LEARNER_KEY: Final = "learner_key"
CONFIG_FIELD_LABEL: Final = "label"
CONFIG_FIELD_LABEL_BUILDER_KEY: Final = "label_builder_key"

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
# A new version keeps a signal only when the bag agrees this strongly. 0.7
# sits above the bulk of the measured bag-agreement distribution, so a
# default run trades on the agreed signals and skips the coin flips.
MINIMUM_CONFIDENCE_DEFAULT: Final = 0.7

# What the Strategies table's "Can it run?" column prints. The
# order is the order they are tested in: a strategy with no version cannot be
# anything else, and a search in flight outranks a missing model because the
# search is what will produce one.
RUNNABILITY_DRAFT_ONLY: Final = "draft_only"
RUNNABILITY_SEARCHING: Final = "searching"
RUNNABILITY_NEEDS_MODEL: Final = "needs_model"
RUNNABILITY_READY: Final = "ready"
RUNNABILITY_STATES: Final[tuple[str, ...]] = (
    RUNNABILITY_READY,
    RUNNABILITY_SEARCHING,
    RUNNABILITY_NEEDS_MODEL,
    RUNNABILITY_DRAFT_ONLY,
)

# Whether the version's pinned indicator configurations are still the active
# ones, which is the "pinned v2" badge in the table.
INDICATOR_PIN_STATE_CURRENT: Final = "current"
INDICATOR_PIN_STATE_BEHIND_ACTIVE: Final = "behind_active"
