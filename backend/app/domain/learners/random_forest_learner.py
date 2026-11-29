"""RandomForestLearner (S-6.6.5).

A bagged random-split-tree ensemble: `bags` RandomTreeLearner trees, each
fitted on a bootstrap sample, with their labels combined by majority vote and
their vote agreement reported as the confidence. It performs no per-split
feature subsampling, so it is a bagged random tree rather than a Breiman
random forest; D-4 records that choice and the reason it is enough here.

The class is a facade over BaggingLearner, which holds the ensemble logic, so
this file contributes a name, the defaults and nothing else.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

import numpy

from app.constants.learners import (
    AGGREGATION_MAJORITY_VOTE,
    DEFAULT_BAGS,
    DEFAULT_LEAF_SIZE,
    TASK_CLASSIFICATION,
)
from app.domain.learners.bagging_learner import BaggingLearner
from app.domain.learners.decision_tree_learner import LearnerTask
from app.domain.learners.random_tree_learner import RandomTreeLearner


class RandomForestLearner:
    def __init__(
        self,
        leaf_size: int = DEFAULT_LEAF_SIZE,
        bags: int = DEFAULT_BAGS,
        task: LearnerTask = TASK_CLASSIFICATION,
        random_state: numpy.random.Generator | None = None,
        verbose: bool = False,
    ) -> None:
        self.leaf_size = leaf_size
        self.bags = bags
        self.task = task
        self.verbose = verbose
        self.random_state = random_state if random_state is not None else numpy.random.default_rng()
        self._ensemble = BaggingLearner(
            learner_factory=lambda: RandomTreeLearner(
                leaf_size=self.leaf_size,
                task=self.task,
                random_state=self.random_state,
            ),
            bags=bags,
            aggregation=AGGREGATION_MAJORITY_VOTE,
            random_state=self.random_state,
            verbose=verbose,
        )

    def add_evidence(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> None:
        self._ensemble.add_evidence(data_x, data_y)

    def query(self, points: numpy.ndarray) -> numpy.ndarray:
        return self._ensemble.query(points)

    def query_with_confidence(self, points: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray]:
        return self._ensemble.query_with_confidence(points)

    @property
    def fitted_trees(self) -> tuple[numpy.ndarray, ...]:
        """Every bag's flat tree array, the fitted state a serializer persists (S-6.17)."""
        return tuple(cast(RandomTreeLearner, bag).fitted_tree for bag in self._ensemble.fitted_bags)

    def restore_trees(self, trees: Sequence[numpy.ndarray]) -> None:
        """Reinstates one bag per stored tree, in the stored order (S-6.17)."""
        self._ensemble.restore_bags([self._restored_bag(tree) for tree in trees])

    def _restored_bag(self, tree: numpy.ndarray) -> RandomTreeLearner:
        bag = RandomTreeLearner(
            leaf_size=self.leaf_size, task=self.task, random_state=self.random_state
        )
        bag.restore_tree(tree)
        return bag
