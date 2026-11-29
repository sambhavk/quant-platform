"""RandomTreeLearner (S-6.6.3), ported from the user's ML4T
`assess_learners/RTLearner.py` and
`p8_strategy_evaluation/strategy_evaluation/RTLearner.py`, merged into a
single learner carrying a `task` (S-25.2).

It differs from DecisionTreeLearner only in how a split is chosen, so it
inherits the flat-array encoding, the traversal and the leaf rule rather than
restating them. `numpy.random` is replaced by an injected Generator (R-16).
"""

from __future__ import annotations

import numpy

from app.constants.learners import (
    DEFAULT_LEAF_SIZE,
    LEARNER_NAME_RANDOM_TREE,
    TASK_CLASSIFICATION,
)
from app.domain.learners.decision_tree_learner import DecisionTreeLearner, LearnerTask


class RandomTreeLearner(DecisionTreeLearner):
    def __init__(
        self,
        leaf_size: int = DEFAULT_LEAF_SIZE,
        task: LearnerTask = TASK_CLASSIFICATION,
        random_state: numpy.random.Generator | None = None,
        verbose: bool = False,
    ) -> None:
        super().__init__(leaf_size=leaf_size, task=task, verbose=verbose)
        self.random_state = random_state if random_state is not None else numpy.random.default_rng()

    @property
    def learner_name(self) -> str:
        return LEARNER_NAME_RANDOM_TREE

    def _candidate_features(
        self, data_x: numpy.ndarray, _data_y: numpy.ndarray, /
    ) -> numpy.ndarray:
        return self.random_state.permutation(data_x.shape[1])

    def _find_split_value(self, feature_values: numpy.ndarray) -> float | None:
        first_value = feature_values[self.random_state.integers(feature_values.size)]
        differing_values = feature_values[feature_values != first_value]
        if differing_values.size == 0:
            return None
        second_value = differing_values[self.random_state.integers(differing_values.size)]
        return float((first_value + second_value) / 2)
