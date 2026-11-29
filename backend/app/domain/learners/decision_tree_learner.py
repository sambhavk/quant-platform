"""DecisionTreeLearner (S-6.6.2), ported from the user's ML4T
`assess_learners/DTLearner.py` with the p8 classification variant merged in as
`task="classification"` (S-25.2). The flat-array encoding, the
correlation-ordered feature choice and the median split rule are unchanged.
"""

from __future__ import annotations

from typing import Literal

import numpy

from app.constants.learners import (
    DEFAULT_LEAF_SIZE,
    LEAF_MARKER,
    LEARNER_KEY_DECISION_TREE,
    TASK_CLASSIFICATION,
    TASK_REGRESSION,
    TREE_FEATURE_COLUMN,
    TREE_LEFT_OFFSET,
    TREE_LEFT_OFFSET_COLUMN,
    TREE_RIGHT_OFFSET_COLUMN,
    TREE_SPLIT_VALUE_COLUMN,
)
from app.domain.learners.label_mode import compute_label_mode
from app.exceptions.untrained_learner_error import UntrainedLearnerError

LearnerTask = Literal["regression", "classification"]


class DecisionTreeLearner:
    """A single tree whose split feature is the one most correlated with the
    target. Subclasses change only how a split is chosen (S-6.6.3)."""

    def __init__(
        self,
        leaf_size: int = DEFAULT_LEAF_SIZE,
        task: LearnerTask = TASK_CLASSIFICATION,
        verbose: bool = False,
    ) -> None:
        self.leaf_size = leaf_size
        self.task = task
        self.verbose = verbose
        self._tree: numpy.ndarray | None = None

    @property
    def learner_name(self) -> str:
        return LEARNER_KEY_DECISION_TREE

    def add_evidence(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> None:
        self._tree = self.build_tree(data_x, data_y)

    def query(self, points: numpy.ndarray) -> numpy.ndarray:
        tree = self._trained_tree()
        predictions = numpy.zeros(points.shape[0])
        for point_index in range(points.shape[0]):
            predictions[point_index] = self._predict_one(tree, points[point_index])
        return predictions

    @property
    def fitted_tree(self) -> numpy.ndarray:
        """The fitted state a LearnerSerializer persists (S-6.17)."""
        return self._trained_tree()

    def restore_tree(self, tree: numpy.ndarray) -> None:
        """Reinstates the fitted state a LearnerSerializer read back (S-6.17)."""
        self._tree = numpy.asarray(tree, dtype=float)

    def build_tree(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> numpy.ndarray:
        if data_x.shape[0] <= self.leaf_size:
            return self._make_leaf(self._leaf_prediction(data_y))

        if numpy.all(data_y == data_y[0]):
            return self._make_leaf(float(data_y[0]))

        split = self._select_split(data_x, data_y)
        if split is None:
            return self._make_leaf(self._leaf_prediction(data_y))

        feature_to_split, split_value = split
        left_mask = data_x[:, feature_to_split] <= split_value
        left_subtree = self.build_tree(data_x[left_mask], data_y[left_mask])
        right_subtree = self.build_tree(data_x[~left_mask], data_y[~left_mask])
        root = numpy.array(
            [
                [
                    feature_to_split,
                    split_value,
                    TREE_LEFT_OFFSET,
                    left_subtree.shape[0] + TREE_LEFT_OFFSET,
                ]
            ]
        )
        return numpy.vstack((root, left_subtree, right_subtree))

    def _select_split(
        self, data_x: numpy.ndarray, data_y: numpy.ndarray
    ) -> tuple[int, float] | None:
        for feature in self._candidate_features(data_x, data_y):
            split_value = self._find_split_value(data_x[:, feature])
            if split_value is not None:
                return int(feature), split_value
        return None

    def _candidate_features(self, data_x: numpy.ndarray, data_y: numpy.ndarray, /) -> numpy.ndarray:
        """The features to try, best first. A subclass that orders them
        differently overrides only this (S-6.6.3)."""
        with numpy.errstate(divide="ignore", invalid="ignore"):
            correlations = numpy.corrcoef(data_x, data_y, rowvar=False)[-1, :-1]
        return numpy.argsort(numpy.nan_to_num(numpy.abs(correlations)))[::-1]

    def _find_split_value(self, feature_values: numpy.ndarray) -> float | None:
        split_value = float(numpy.median(feature_values))
        if not numpy.all(feature_values <= split_value):
            return split_value
        below_median = feature_values[feature_values < split_value]
        if below_median.size == 0:
            return None
        return float(below_median.max())

    def _leaf_prediction(self, data_y: numpy.ndarray) -> float:
        if self.task == TASK_REGRESSION:
            return float(data_y.mean())
        return compute_label_mode(data_y)

    def _make_leaf(self, prediction: float) -> numpy.ndarray:
        return numpy.array([[LEAF_MARKER, prediction, numpy.nan, numpy.nan]])

    def _predict_one(self, tree: numpy.ndarray, point: numpy.ndarray) -> float:
        node_index = 0
        while tree[node_index, TREE_FEATURE_COLUMN] != LEAF_MARKER:
            node = tree[node_index]
            if point[int(node[TREE_FEATURE_COLUMN])] <= node[TREE_SPLIT_VALUE_COLUMN]:
                node_index += int(node[TREE_LEFT_OFFSET_COLUMN])
            else:
                node_index += int(node[TREE_RIGHT_OFFSET_COLUMN])
        return float(tree[node_index, TREE_SPLIT_VALUE_COLUMN])

    def _trained_tree(self) -> numpy.ndarray:
        if self._tree is None:
            raise UntrainedLearnerError(details={"learner": self.learner_name})
        return self._tree
