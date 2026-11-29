"""LearnerSerializer for the decision_tree family (S-6.17).

The flat tree array is the model; leaf_size and task travel with it because a
restored tree must answer a query the way the fitted one did, and the leaf
rule depends on the task.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

import numpy

from app.constants.learners import LEARNER_KEY_DECISION_TREE
from app.domain.learners.decision_tree_learner import DecisionTreeLearner, LearnerTask
from app.domain.learners.learner_serializer import LearnerSerializer

STATE_KEY_TREE = "tree"
STATE_KEY_LEAF_SIZE = "leaf_size"
STATE_KEY_TASK = "task"


class DecisionTreeSerializer(LearnerSerializer[DecisionTreeLearner]):
    @property
    def learner_key(self) -> str:
        return LEARNER_KEY_DECISION_TREE

    def to_state(self, learner: DecisionTreeLearner) -> dict[str, numpy.ndarray]:
        return {
            STATE_KEY_TREE: learner.fitted_tree,
            STATE_KEY_LEAF_SIZE: numpy.asarray(learner.leaf_size),
            STATE_KEY_TASK: numpy.asarray(learner.task),
        }

    def from_state(
        self, state: Mapping[str, numpy.ndarray], parameters: Mapping[str, object]
    ) -> DecisionTreeLearner:
        del parameters  # the stored state carries every value the tree needs
        learner = DecisionTreeLearner(
            leaf_size=int(state[STATE_KEY_LEAF_SIZE].item()),
            task=cast(LearnerTask, str(state[STATE_KEY_TASK].item())),
        )
        learner.restore_tree(state[STATE_KEY_TREE])
        return learner
