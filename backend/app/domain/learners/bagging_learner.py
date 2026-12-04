"""Bootstrap-aggregating ensemble over any inner learner.

Trains one inner learner per bag on a bootstrap sample of the training rows
and aggregates their predictions, by mean for regression or majority vote for
classification. Vote agreement is exposed separately as
`query_with_confidence`. Bags are built through an injected `learner_factory`
rather than a learner class plus kwargs, and sampling draws from an injected
Generator so a trained ensemble is reproducible.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Literal

import numpy

from app.constants.learners import (
    AGGREGATION_MAJORITY_VOTE,
    AGGREGATION_MEAN,
    BAG_AXIS,
    DEFAULT_BAGGING_BAGS,
    LEARNER_NAME_BAGGING,
)
from app.domain.learners.label_mode import compute_label_mode
from app.domain.learners.learner import Learner
from app.exceptions.untrained_learner_error import UntrainedLearnerError

Aggregation = Literal["mean", "majority_vote"]


class BaggingLearner:
    def __init__(
        self,
        learner_factory: Callable[[], Learner],
        bags: int = DEFAULT_BAGGING_BAGS,
        aggregation: Aggregation = AGGREGATION_MAJORITY_VOTE,
        random_state: numpy.random.Generator | None = None,
        verbose: bool = False,
    ) -> None:
        self.learner_factory = learner_factory
        self.bags = bags
        self.aggregation = aggregation
        self.verbose = verbose
        self.random_state = random_state if random_state is not None else numpy.random.default_rng()
        self._ensemble: list[Learner] = []
        self._aggregators: dict[str, Callable[[numpy.ndarray], numpy.ndarray]] = {
            AGGREGATION_MEAN: self._aggregate_by_mean,
            AGGREGATION_MAJORITY_VOTE: self._aggregate_by_majority_vote,
        }

    def add_evidence(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> None:
        self._ensemble = [self._train_bag(data_x, data_y) for _ in range(self.bags)]

    def query(self, points: numpy.ndarray) -> numpy.ndarray:
        predictions, _ = self.query_with_confidence(points)
        return predictions

    def query_with_confidence(self, points: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray]:
        bag_predictions = self._bag_predictions(points)
        aggregated = self._aggregators[self.aggregation](bag_predictions)
        agreement = (bag_predictions == aggregated).mean(axis=BAG_AXIS)
        return aggregated, numpy.asarray(agreement)

    @property
    def fitted_bags(self) -> tuple[Learner, ...]:
        """The trained bags a LearnerSerializer reads the ensemble from."""
        if not self._ensemble:
            raise UntrainedLearnerError(details={"learner": LEARNER_NAME_BAGGING})
        return tuple(self._ensemble)

    def restore_bags(self, bags: Sequence[Learner]) -> None:
        """Reinstates an ensemble a LearnerSerializer read back."""
        self._ensemble = list(bags)

    def _bag_predictions(self, points: numpy.ndarray) -> numpy.ndarray:
        if not self._ensemble:
            raise UntrainedLearnerError(details={"learner": LEARNER_NAME_BAGGING})
        return numpy.array([bag_learner.query(points) for bag_learner in self._ensemble])

    def _aggregate_by_mean(self, bag_predictions: numpy.ndarray) -> numpy.ndarray:
        return numpy.asarray(bag_predictions.mean(axis=BAG_AXIS))

    def _aggregate_by_majority_vote(self, bag_predictions: numpy.ndarray) -> numpy.ndarray:
        return numpy.apply_along_axis(compute_label_mode, BAG_AXIS, bag_predictions)

    def _train_bag(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> Learner:
        row_count = data_x.shape[0]
        indices = self.random_state.choice(row_count, row_count, replace=True)
        bag_learner = self.learner_factory()
        bag_learner.add_evidence(data_x[indices], data_y[indices])
        return bag_learner
