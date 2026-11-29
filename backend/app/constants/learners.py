"""Learner-family keys, label construction and discretization constants
(S-11.5). There is no tuning.py in Phase 1: parameter optimization is deferred
(D-6, S-6.8d), so its constants would configure code that does not exist."""

from __future__ import annotations

from typing import Final

LEARNER_KEY_LINEAR_REGRESSION: Final = "linear_regression"
LEARNER_KEY_DECISION_TREE: Final = "decision_tree"
LEARNER_KEY_RANDOM_FOREST: Final = "random_forest"
LEARNER_KEY_Q_LEARNING: Final = "q_learning"
LEARNER_KEYS: Final[tuple[str, ...]] = (
    LEARNER_KEY_LINEAR_REGRESSION,
    LEARNER_KEY_DECISION_TREE,
    LEARNER_KEY_RANDOM_FOREST,
    LEARNER_KEY_Q_LEARNING,
)

LEAF_MARKER: Final = -1
TIE_BREAK_LABEL: Final = 0
DEFAULT_LEAF_SIZE: Final = 5
DEFAULT_BAGS: Final = 50
MINIMUM_TRAINING_ROWS: Final = 60
DEFAULT_FORWARD_DAYS: Final = 10
DEFAULT_BUY_QUANTILE: Final = 0.67
DEFAULT_SELL_QUANTILE: Final = 0.33
ROUND_TRIP_TRADE_COUNT: Final = 2
DEFAULT_MINIMUM_HOLDING_DAYS: Final = 5
DEFAULT_DISCRETIZER_BIN_COUNT: Final = 10
Q_LEARNING_TRAINING_EPOCHS: Final = 50
