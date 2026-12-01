"""Learner-family keys, label construction and discretization constants
(S-11.5). There is no tuning.py in Phase 1: parameter optimization is deferred
(D-6, S-6.8d), so its constants would configure code that does not exist."""

from __future__ import annotations

from typing import Final

LEARNER_KEY_LINEAR_REGRESSION: Final = "linear_regression"
LEARNER_KEY_DECISION_TREE: Final = "decision_tree"
LEARNER_KEY_RANDOM_FOREST: Final = "random_forest"
LEARNER_KEY_Q_LEARNING: Final = "q_learning"
# The families whose own method is a real search, and which therefore also
# offer the "none" opt-out as an alternative. Linear regression is absent
# because its own method already is that opt-out (S-25.2 G-5).
SEARCHING_LEARNER_KEYS: Final[tuple[str, ...]] = (
    LEARNER_KEY_DECISION_TREE,
    LEARNER_KEY_RANDOM_FOREST,
    LEARNER_KEY_Q_LEARNING,
)
LEARNER_KEYS: Final[tuple[str, ...]] = (
    LEARNER_KEY_LINEAR_REGRESSION,
    LEARNER_KEY_DECISION_TREE,
    LEARNER_KEY_RANDOM_FOREST,
    LEARNER_KEY_Q_LEARNING,
)

LEARNER_LABEL_LINEAR_REGRESSION: Final = "Linear regression"
LEARNER_LABEL_DECISION_TREE: Final = "Decision tree"
LEARNER_LABEL_RANDOM_FOREST: Final = "Random forest"
LEARNER_LABEL_Q_LEARNING: Final = "Q-learning"

# Names carried in the details of a learner error. The four families use their
# catalog key; the two internal learners have no catalog entry of their own.
LEARNER_NAME_RANDOM_TREE: Final = "random_tree"
LEARNER_NAME_BAGGING: Final = "bagging"

LABEL_KIND_CLASS: Final = "class"
LABEL_KIND_REWARD: Final = "reward"

TASK_REGRESSION: Final = "regression"
TASK_CLASSIFICATION: Final = "classification"

AGGREGATION_MEAN: Final = "mean"
AGGREGATION_MAJORITY_VOTE: Final = "majority_vote"

LEAF_MARKER: Final = -1
TIE_BREAK_LABEL: Final = 0
DEFAULT_LEAF_SIZE: Final = 5
DEFAULT_BAGS: Final = 50

# A flat tree row is [feature_index, split_value, left_offset, right_offset];
# a leaf row is [LEAF_MARKER, prediction, nan, nan] (S-6.6.2).
TREE_FEATURE_COLUMN: Final = 0
TREE_SPLIT_VALUE_COLUMN: Final = 1
TREE_LEFT_OFFSET_COLUMN: Final = 2
TREE_RIGHT_OFFSET_COLUMN: Final = 3
TREE_LEFT_OFFSET: Final = 1

MINIMUM_LEAF_SIZE: Final = 1
MAXIMUM_LEAF_SIZE: Final = 500
MINIMUM_BAGS: Final = 1
MAXIMUM_BAGS: Final = 500
DEFAULT_BAGGING_BAGS: Final = 20
BAG_AXIS: Final = 0

DEFAULT_NUM_STATES: Final = 1000
DEFAULT_NUM_ACTIONS: Final = 3
DEFAULT_ALPHA: Final = 0.2
DEFAULT_GAMMA: Final = 0.9
DEFAULT_RANDOM_ACTION_RATE: Final = 0.5
DEFAULT_RANDOM_ACTION_DECAY_RATE: Final = 0.99
DEFAULT_DYNA: Final = 0
GREEDY_RANDOM_ACTION_RATE: Final = 0.0
MINIMUM_RATE: Final = 0.0
MAXIMUM_RATE: Final = 1.0
MINIMUM_DYNA: Final = 0
MAXIMUM_DYNA: Final = 500
# The learner's own stopping tolerance. The search's budget and patience
# constants live in the search constants module (S-11.8), which configures the
# search rather than the learner.
DEFAULT_CONVERGENCE_TOLERANCE: Final = 1e-4
MINIMUM_TRAINING_ROWS: Final = 60
DEFAULT_FORWARD_DAYS: Final = 10
DEFAULT_BUY_QUANTILE: Final = 0.67
DEFAULT_SELL_QUANTILE: Final = 0.33
ROUND_TRIP_TRADE_COUNT: Final = 2
DEFAULT_MINIMUM_HOLDING_DAYS: Final = 5
DEFAULT_DISCRETIZER_BIN_COUNT: Final = 10
Q_LEARNING_TRAINING_EPOCHS: Final = 50

# What the Storage tab prints beside each artifact (S-25.2 G-6). The first two
# are rows the reconciliation walk passes over; the last three are the
# disagreements it reports.
ARTIFACT_STATE_MATCHES: Final = "matches"
ARTIFACT_STATE_SUPERSEDED: Final = "superseded"
ARTIFACT_STATE_FILE_MISSING: Final = "file_missing"
ARTIFACT_STATE_DIGEST_MISMATCH: Final = "digest_mismatch"
ARTIFACT_STATE_ORPHAN: Final = "orphan"
ARTIFACT_STATES: Final[tuple[str, ...]] = (
    ARTIFACT_STATE_MATCHES,
    ARTIFACT_STATE_SUPERSEDED,
    ARTIFACT_STATE_FILE_MISSING,
    ARTIFACT_STATE_DIGEST_MISMATCH,
    ARTIFACT_STATE_ORPHAN,
)
# How a version is labelled in that list: "Momentum tree v8".
STRATEGY_VERSION_LABEL: Final = "{strategy_name} v{version_number}"
