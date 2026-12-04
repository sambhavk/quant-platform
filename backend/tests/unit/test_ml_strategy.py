"""The Learner is a stub returning scripted predictions and confidences: the
subject under test is the filter chain, which a trained model would make
non-deterministic."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.constants.labeling import LABEL_KIND_CLASS, LABEL_KIND_REWARD
from app.constants.learners import LEARNER_KEY_Q_LEARNING, LEARNER_KEY_RANDOM_FOREST
from app.constants.strategies import (
    MINIMUM_CONFIDENCE_DEFAULT,
    POSITION_CASH,
    POSITION_LONG,
    POSITION_SHORT,
)
from app.domain.labeling.quantile_discretizer import QuantileDiscretizer
from app.domain.learners.learner_definition import LearnerDefinition
from app.domain.strategies.ml_strategy import MLStrategy
from app.exceptions.discretizer_required_error import DiscretizerRequiredError
from app.exceptions.feature_column_mismatch_error import FeatureColumnMismatchError
from app.models.api.indicator_spec_config import IndicatorSpecConfig
from app.models.api.label_thresholds import LabelThresholds
from app.models.api.ml_strategy_config import MLStrategyConfig

FEATURE_COLUMNS = ("bollinger", "momentum")
NO_HOLDING_PERIOD = 1
BIN_COUNT = 4
CHOSEN_MINIMUM_CONFIDENCE = 0.7


class ScriptedLearner:
    """Returns the predictions it was handed, so a filter case asserts on the
    filter and not on a model. It deliberately has no query_with_confidence:
    MLStrategy picks the confidence path by structural type, so a stub
    carrying the method would always take it."""

    def __init__(self, predictions: list[float]) -> None:
        self._predictions = np.array(predictions, dtype=float)
        self.queried_points: np.ndarray | None = None

    def add_evidence(self, data_x: np.ndarray, data_y: np.ndarray) -> None:
        del data_x, data_y

    def query(self, points: np.ndarray) -> np.ndarray:
        self.queried_points = points
        return self._predictions[: points.shape[0]]


class ScriptedConfidenceLearner(ScriptedLearner):
    def __init__(self, predictions: list[float], confidences: list[float]) -> None:
        super().__init__(predictions)
        self._confidences = np.array(confidences, dtype=float)

    def query_with_confidence(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        predictions = self.query(points)
        return predictions, self._confidences[: points.shape[0]]


def _definition(
    requires_discretized_features: bool = False, label_kind: str = LABEL_KIND_CLASS
) -> LearnerDefinition:
    return LearnerDefinition(
        key=LEARNER_KEY_Q_LEARNING if requires_discretized_features else LEARNER_KEY_RANDOM_FOREST,
        label="stub",
        factory=lambda: ScriptedLearner([0.0]),
        parameters=(),
        requires_discretized_features=requires_discretized_features,
        label_kind=label_kind,  # type: ignore[arg-type]
    )


def _config(
    minimum_confidence: float = 0.0,
    minimum_holding_days: int = NO_HOLDING_PERIOD,
    allow_short: bool = True,
) -> MLStrategyConfig:
    return MLStrategyConfig(
        indicators=tuple(
            IndicatorSpecConfig(indicator_key=column, column_name=column)
            for column in FEATURE_COLUMNS
        ),
        learner_key=LEARNER_KEY_RANDOM_FOREST,
        minimum_confidence=minimum_confidence,
        minimum_holding_days=minimum_holding_days,
        allow_short=allow_short,
    )


def _frame(rows: int, columns: tuple[str, ...] = FEATURE_COLUMNS) -> pd.DataFrame:
    index = pd.bdate_range("2024-01-01", periods=rows)
    return pd.DataFrame(
        {column: np.linspace(-1.0, 1.0, rows) + offset for offset, column in enumerate(columns)},
        index=index,
    )


def test_a_classifier_prediction_is_already_a_position() -> None:
    frame = _frame(4)
    learner = ScriptedLearner([1.0, 1.0, -1.0, 0.0])
    strategy = MLStrategy(_config(), learner, _definition())

    positions = strategy.target_positions(frame, frame[FEATURE_COLUMNS[0]])

    assert positions.tolist() == [POSITION_LONG, POSITION_LONG, POSITION_SHORT, POSITION_CASH]
    assert positions.index.equals(frame.index)


def test_a_regression_prediction_is_mapped_through_the_training_thresholds() -> None:
    """A regression learner predicts a forward return, not a label, so the
    thresholds the labels were cut at are what turn it into a position."""
    frame = _frame(4)
    learner = ScriptedLearner([0.05, 0.0, -0.05, 0.02])
    strategy = MLStrategy(
        _config(),
        learner,
        _definition(),
        label_thresholds=LabelThresholds(buy_threshold=0.03, sell_threshold=-0.03),
    )

    positions = strategy.target_positions(frame, frame[FEATURE_COLUMNS[0]])

    assert positions.tolist() == [POSITION_LONG, POSITION_CASH, POSITION_SHORT, POSITION_CASH]


def test_an_unconfident_bar_holds_the_previous_position() -> None:
    frame = _frame(4)
    learner = ScriptedConfidenceLearner([1.0, -1.0, -1.0, 0.0], [0.9, 0.1, 0.9, 0.9])
    strategy = MLStrategy(_config(minimum_confidence=0.5), learner, _definition())

    positions = strategy.target_positions(frame, frame[FEATURE_COLUMNS[0]])

    assert positions.tolist() == [POSITION_LONG, POSITION_LONG, POSITION_SHORT, POSITION_CASH]


def test_the_holding_period_suppresses_an_early_change() -> None:
    """Collapsing the holding period to one bar when costs are zero is
    deliberately not done: one user parameter must not silently override
    another."""
    frame = _frame(6)
    learner = ScriptedLearner([1.0, -1.0, -1.0, -1.0, -1.0, -1.0])
    strategy = MLStrategy(_config(minimum_holding_days=3), learner, _definition())

    positions = strategy.target_positions(frame, frame[FEATURE_COLUMNS[0]])

    assert positions.tolist() == [
        POSITION_LONG,
        POSITION_LONG,
        POSITION_LONG,
        POSITION_SHORT,
        POSITION_SHORT,
        POSITION_SHORT,
    ]


def test_a_short_prediction_is_clamped_to_cash_when_shorting_is_off() -> None:
    frame = _frame(3)
    learner = ScriptedLearner([-1.0, -1.0, 1.0])
    strategy = MLStrategy(_config(allow_short=False), learner, _definition())

    positions = strategy.target_positions(frame, frame[FEATURE_COLUMNS[0]])

    assert positions.tolist() == [POSITION_CASH, POSITION_CASH, POSITION_LONG]


def test_a_reordered_feature_frame_is_rejected() -> None:
    """Feature two fed into the split learned for feature one would produce
    predictions that look plausible and mean nothing."""
    frame = _frame(3, columns=tuple(reversed(FEATURE_COLUMNS)))
    strategy = MLStrategy(_config(), ScriptedLearner([0.0, 0.0, 0.0]), _definition())

    with pytest.raises(FeatureColumnMismatchError) as raised:
        strategy.target_positions(frame, frame.iloc[:, 0])

    assert raised.value.error_code == "ERR_FEATURE_MISMATCH"
    assert raised.value.details["expected_columns"] == list(FEATURE_COLUMNS)


def test_a_discretized_family_without_a_discretizer_is_rejected() -> None:
    frame = _frame(3)
    strategy = MLStrategy(
        _config(),
        ScriptedLearner([0.0, 0.0, 0.0]),
        _definition(requires_discretized_features=True, label_kind=LABEL_KIND_REWARD),
    )

    with pytest.raises(DiscretizerRequiredError) as raised:
        strategy.target_positions(frame, frame[FEATURE_COLUMNS[0]])

    assert raised.value.error_code == "ERR_DISCRETIZER_REQUIRED"


def test_a_discretized_family_is_queried_with_one_state_column() -> None:
    frame = _frame(8)
    discretizer = QuantileDiscretizer(bin_count=BIN_COUNT)
    discretizer.fit(frame)
    learner = ScriptedLearner([0.0] * 8)
    strategy = MLStrategy(
        _config(),
        learner,
        _definition(requires_discretized_features=True, label_kind=LABEL_KIND_REWARD),
        discretizer=discretizer,
    )

    strategy.target_positions(frame, frame[FEATURE_COLUMNS[0]])

    assert learner.queried_points is not None
    assert learner.queried_points.shape == (8, 1)
    assert (learner.queried_points < discretizer.state_count).all()


def test_an_omitted_minimum_confidence_resolves_to_the_canonical_default() -> None:
    """A version posted without the field is stored with the default, which is
    what the user measured and chose, not a permissive zero."""
    config = MLStrategyConfig.model_validate(
        {
            "indicators": [
                {"indicator_key": column, "column_name": column} for column in FEATURE_COLUMNS
            ],
            "learner_key": LEARNER_KEY_RANDOM_FOREST,
        }
    )

    assert config.minimum_confidence == MINIMUM_CONFIDENCE_DEFAULT
    assert MINIMUM_CONFIDENCE_DEFAULT == CHOSEN_MINIMUM_CONFIDENCE
