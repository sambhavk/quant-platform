"""A trained learner wrapped as a Strategy (S-6.10).

The filters are the user's own p8 testPolicy and _filter_position_changes,
with one behavioural change S-25.5 names: ML4T collapses
minimum_holding_days to 1 when costs are zero, and that is not reproduced
here. Silently overriding one of the user's parameters from the value of
another is hidden coupling, and a zero-cost experiment is exactly where a
holding period still has to be honoured for the comparison to mean anything.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.constants.strategies import POSITION_CASH, POSITION_LONG, POSITION_SHORT
from app.domain.labeling.feature_discretizer import FeatureDiscretizer
from app.domain.learners.confidence_learner import ConfidenceLearner
from app.domain.learners.learner import Learner
from app.domain.learners.learner_definition import LearnerDefinition
from app.exceptions.discretizer_required_error import DiscretizerRequiredError
from app.exceptions.feature_column_mismatch_error import FeatureColumnMismatchError
from app.models.api.label_thresholds import LabelThresholds
from app.models.api.ml_strategy_config import MLStrategyConfig

FULL_CONFIDENCE = 1.0
STATE_COLUMN = "state"


class MLStrategy:
    def __init__(
        self,
        config: MLStrategyConfig,
        learner: Learner,
        learner_definition: LearnerDefinition,
        discretizer: FeatureDiscretizer | None = None,
        label_thresholds: LabelThresholds | None = None,
    ) -> None:
        self._config = config
        self._learner = learner
        self._learner_definition = learner_definition
        self._discretizer = discretizer
        self._label_thresholds = label_thresholds

    def target_positions(self, indicator_frame: pd.DataFrame, prices: pd.Series) -> pd.Series:
        del prices  # the learner reads features, not prices
        features = self._features(indicator_frame)
        predictions, confidences = self._predict(features)
        raw_positions = self._to_positions(predictions)
        filtered = self._apply_filters(raw_positions, confidences)
        return pd.Series(filtered, index=indicator_frame.index, dtype=int)

    def _features(self, indicator_frame: pd.DataFrame) -> np.ndarray:
        """The column set and its order are part of what was trained: a
        reordered frame would feed feature two into the split learned for
        feature one."""
        expected = self._config.feature_columns
        actual = tuple(str(column) for column in indicator_frame.columns)
        if actual != expected:
            raise FeatureColumnMismatchError(
                details={"expected_columns": list(expected), "actual_columns": list(actual)}
            )
        frame = indicator_frame.loc[:, list(expected)]
        if not self._learner_definition.requires_discretized_features:
            return frame.to_numpy(dtype=float)
        if self._discretizer is None:
            raise DiscretizerRequiredError(details={"learner_key": self._config.learner_key})
        states = self._discretizer.transform(frame)
        return states.to_numpy(dtype=float).reshape(-1, 1)

    def _predict(self, features: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if isinstance(self._learner, ConfidenceLearner):
            predictions, confidences = self._learner.query_with_confidence(features)
            return np.asarray(predictions, dtype=float), np.asarray(confidences, dtype=float)
        predictions = np.asarray(self._learner.query(features), dtype=float)
        return predictions, np.full(predictions.shape[0], FULL_CONFIDENCE)

    def _to_positions(self, predictions: np.ndarray) -> np.ndarray:
        """A classifier and a Q-learner already predict a position. A
        regression learner predicts a forward return, so it is mapped through
        the thresholds the labels were cut at."""
        if self._label_thresholds is None:
            return np.clip(np.rint(predictions), POSITION_SHORT, POSITION_LONG).astype(int)
        positions = np.full(predictions.shape[0], POSITION_CASH, dtype=int)
        positions[predictions >= self._label_thresholds.buy_threshold] = POSITION_LONG
        positions[predictions <= self._label_thresholds.sell_threshold] = POSITION_SHORT
        return positions

    def _apply_filters(self, raw_positions: np.ndarray, confidences: np.ndarray) -> list[int]:
        """One pass: an unconfident bar holds the previous position, and a
        change is suppressed until the holding period has elapsed."""
        held: list[int] = []
        current = POSITION_CASH
        bars_since_change = self._config.minimum_holding_days
        for position, confidence in zip(raw_positions, confidences, strict=True):
            clamped = self._clamp(int(position))
            is_confident = float(confidence) >= self._config.minimum_confidence
            has_held_long_enough = bars_since_change >= self._config.minimum_holding_days
            if clamped != current and is_confident and has_held_long_enough:
                current = clamped
                bars_since_change = 0
            bars_since_change += 1
            held.append(current)
        return held

    def _clamp(self, position: int) -> int:
        if position < POSITION_CASH and not self._config.allow_short:
            return POSITION_CASH
        return position
