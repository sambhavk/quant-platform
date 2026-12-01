"""Period floors and the per-family hyperparameter candidate lists (S-11.8).
Every candidate list lives here, so widening a search is a constant change
rather than a code change, and A-5's cost bound is readable in one place."""

from __future__ import annotations

from typing import Final

MINIMUM_PERIOD_TRADING_DAYS: Final = 60
STANDARD_ERROR_MULTIPLE: Final = 3.0
DEFAULT_SEARCH_OBJECTIVE: Final = "sharpe_ratio"

SEARCH_KEY_LEAF_SIZE_SWEEP: Final = "leaf_size_sweep"
SEARCH_KEY_LEAF_SIZE_BAG_COUNT_GRID: Final = "leaf_size_bag_count_grid"
SEARCH_KEY_Q_LEARNING_SCHEDULE: Final = "q_learning_schedule"
SEARCH_KEY_NONE: Final = "none"

# What the Search tab calls each method. Beside the keys rather than in the
# frontend, for the same reason the learner labels are: the catalog is what the
# screen reads, so a method registered later needs no edit there (R-18).
SEARCH_LABEL_LEAF_SIZE_SWEEP: Final = "Leaf size sweep"
SEARCH_LABEL_LEAF_SIZE_BAG_COUNT_GRID: Final = "Leaf size and bag count grid"
SEARCH_LABEL_Q_LEARNING_SCHEDULE: Final = "Exploration schedule sweep"
SEARCH_LABEL_NONE: Final = "None - use the learner values"

# The most candidates one search may enumerate, however the caller widens the
# grid. The product of four value sets grows quietly, and every candidate is
# fitted `repeat_count` times on real bars, so the bound of A-5 is enforced
# where it can still be refused rather than discovered in the worker.
MAXIMUM_CANDIDATE_COMBINATIONS: Final = 64

DECISION_TREE_LEAF_SIZE_CANDIDATES: Final[tuple[int, ...]] = (1, 5, 10, 20, 30, 50)
DECISION_TREE_REPEAT_COUNT: Final = 1

RANDOM_FOREST_LEAF_SIZE_CANDIDATES: Final[tuple[int, ...]] = (5, 8, 12, 20, 30)
RANDOM_FOREST_BAG_COUNT_CANDIDATES: Final[tuple[int, ...]] = (20, 30, 50)
RANDOM_FOREST_REPEAT_COUNT: Final = 5

Q_LEARNING_ALPHA_CANDIDATES: Final[tuple[float, ...]] = (0.1, 0.2, 0.5)
Q_LEARNING_GAMMA_CANDIDATES: Final[tuple[float, ...]] = (0.9, 0.95)
Q_LEARNING_RAR_DECAY_CANDIDATES: Final[tuple[float, ...]] = (0.99, 0.999)
Q_LEARNING_DYNA_CANDIDATES: Final[tuple[int, ...]] = (0, 50)
Q_LEARNING_REPEAT_COUNT: Final = 3
Q_LEARNING_EPOCH_BUDGET: Final = 50
Q_LEARNING_PATIENCE_EPOCHS: Final = 5
Q_LEARNING_CONVERGENCE_TOLERANCE: Final = 1e-4
Q_LEARNING_MAX_TRIALS: Final = 24

SELECTION_MODE_RECOMMENDED: Final = "recommended"
SELECTION_MODE_USER_OVERRIDE: Final = "user_override"
SELECTION_MODE_MANUAL: Final = "manual"
SELECTION_MODES: Final[tuple[str, ...]] = (
    SELECTION_MODE_RECOMMENDED,
    SELECTION_MODE_USER_OVERRIDE,
    SELECTION_MODE_MANUAL,
)

FITTED_ON_TRAINING: Final = "training"
FITTED_ON_TRAINING_AND_VALIDATION: Final = "training_and_validation"
FITTED_ON_VALUES: Final[tuple[str, ...]] = (FITTED_ON_TRAINING, FITTED_ON_TRAINING_AND_VALIDATION)
UNKNOWN_FITTED_ON_MESSAGE: Final = f"fitted_on must be one of {', '.join(FITTED_ON_VALUES)}."
