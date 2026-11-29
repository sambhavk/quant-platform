"""LearnerSerializer for the random_forest family (S-6.17).

An ensemble is its bags' trees. Each bag's flat array is stored under its own
positional name rather than stacked, because bags differ in depth and a ragged
stack would need an object array - which is exactly the pickle-shaped thing the
artifact format refuses.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

import numpy

from app.constants.learners import LEARNER_KEY_RANDOM_FOREST
from app.domain.learners.decision_tree_learner import LearnerTask
from app.domain.learners.learner_serializer import LearnerSerializer
from app.domain.learners.random_forest_learner import RandomForestLearner

STATE_KEY_BAGS = "bags"
STATE_KEY_LEAF_SIZE = "leaf_size"
STATE_KEY_TASK = "task"
STATE_KEY_TREE_TEMPLATE = "tree_{index}"


class RandomForestSerializer(LearnerSerializer[RandomForestLearner]):
    @property
    def learner_key(self) -> str:
        return LEARNER_KEY_RANDOM_FOREST

    def to_state(self, learner: RandomForestLearner) -> dict[str, numpy.ndarray]:
        trees = learner.fitted_trees
        state: dict[str, numpy.ndarray] = {
            STATE_KEY_BAGS: numpy.asarray(len(trees)),
            STATE_KEY_LEAF_SIZE: numpy.asarray(learner.leaf_size),
            STATE_KEY_TASK: numpy.asarray(learner.task),
        }
        for index, tree in enumerate(trees):
            state[STATE_KEY_TREE_TEMPLATE.format(index=index)] = tree
        return state

    def from_state(
        self, state: Mapping[str, numpy.ndarray], parameters: Mapping[str, object]
    ) -> RandomForestLearner:
        del parameters  # the stored state carries every value the ensemble needs
        bags = int(state[STATE_KEY_BAGS].item())
        learner = RandomForestLearner(
            leaf_size=int(state[STATE_KEY_LEAF_SIZE].item()),
            bags=bags,
            task=cast(LearnerTask, str(state[STATE_KEY_TASK].item())),
        )
        learner.restore_trees(
            [state[STATE_KEY_TREE_TEMPLATE.format(index=index)] for index in range(bags)]
        )
        return learner
