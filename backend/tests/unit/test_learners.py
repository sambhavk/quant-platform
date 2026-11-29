"""Unit cases for the four learner families (S-6.6): AC-learn-1 … AC-learn-5
plus one case per error class. Every stochastic learner is given
numpy.random.default_rng(42), so each case is reproducible (R-16)."""

from __future__ import annotations

from pathlib import Path

import numpy
import pytest

from app.constants.errors import (
    ERR_DEGENERATE_DESIGN_MATRIX,
    ERR_LEARNER_NOT_TRAINED,
    ERR_STATE_OUT_OF_RANGE,
    ERR_UNKNOWN_LEARNER,
)
from app.constants.learners import (
    LEARNER_KEY_DECISION_TREE,
    LEARNER_KEY_LINEAR_REGRESSION,
    LEARNER_KEY_Q_LEARNING,
    LEARNER_KEY_RANDOM_FOREST,
    TASK_CLASSIFICATION,
    TASK_REGRESSION,
)
from app.constants.simulation import ACTION_TO_POSITION
from app.domain.learners.builtin_learners import register_builtin_learners
from app.domain.learners.decision_tree_learner import DecisionTreeLearner
from app.domain.learners.learner import Learner
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.learners.linear_regression_learner import LinearRegressionLearner
from app.domain.learners.q_learning_learner import QLearningLearner
from app.domain.learners.random_forest_learner import RandomForestLearner
from app.exceptions.degenerate_design_matrix_error import DegenerateDesignMatrixError
from app.exceptions.invalid_state_index_error import InvalidStateIndexError
from app.exceptions.unknown_learner_error import UnknownLearnerError
from app.exceptions.untrained_learner_error import UntrainedLearnerError

FIXTURE_DIRECTORY = Path(__file__).resolve().parent.parent / "fixtures"
SEED = 42
LINEAR_RMSE_TOLERANCE = 1e-8
MINIMUM_TRAINING_ACCURACY = 0.6
CLASS_ROW_COUNT = 600
STATE_COUNT = 4
BARS_PER_STATE = 400
# Per-state bar reward of the toy world. No state is flat, so every state has
# one unambiguous optimal action.
STATE_REWARDS = (1.0, -1.0, 2.0, -2.0)
LONG_ACTION = ACTION_TO_POSITION.index(1)
SHORT_ACTION = ACTION_TO_POSITION.index(-1)
# The catalog default schedule (rar 0.5, radr 0.99) stops exploring after a few
# hundred updates, which leaves most of a 12-cell Q table never visited. The
# learning schedule is exactly what QLearningScheduleSearch searches (S-6.23.3),
# so this case supplies one that explores the whole table before exploiting it.
EXPLORING_RANDOM_ACTION_RATE = 1.0
SLOW_RANDOM_ACTION_DECAY_RATE = 0.9995


def _load_dataset(filename: str) -> tuple[numpy.ndarray, numpy.ndarray]:
    with numpy.load(FIXTURE_DIRECTORY / filename) as dataset:
        return dataset["data_x"], dataset["data_y"]


def _root_mean_squared_error(actual: numpy.ndarray, predicted: numpy.ndarray) -> float:
    return float(numpy.sqrt(numpy.mean((actual - predicted) ** 2)))


def _build_three_class_dataset() -> tuple[numpy.ndarray, numpy.ndarray]:
    random_state = numpy.random.default_rng(SEED)
    data_x = random_state.uniform(-1.0, 1.0, size=(CLASS_ROW_COUNT, 3))
    score = data_x[:, 0] + data_x[:, 1]
    data_y = numpy.zeros(CLASS_ROW_COUNT)
    data_y[score > 0.5] = 1.0
    data_y[score < -0.5] = -1.0
    return data_x, data_y


def _build_reward_world() -> tuple[numpy.ndarray, numpy.ndarray]:
    """A cycling state series whose next-bar reward is decided by the state the
    agent acted from, so each state has a known optimal action."""
    states = numpy.tile(numpy.arange(STATE_COUNT), BARS_PER_STATE)
    rewards = numpy.zeros(states.size)
    for bar_index in range(1, states.size):
        rewards[bar_index] = STATE_REWARDS[states[bar_index - 1]]
    return states.reshape(-1, 1), rewards


def test_linear_regression_fits_a_linear_dataset_exactly() -> None:
    """AC-learn-1."""
    data_x, data_y = _load_dataset("linear_dataset.npz")
    learner = LinearRegressionLearner()

    learner.add_evidence(data_x, data_y)

    assert _root_mean_squared_error(data_y, learner.query(data_x)) < LINEAR_RMSE_TOLERANCE


def test_decision_tree_beats_linear_regression_on_a_step_function() -> None:
    """AC-learn-2."""
    data_x, data_y = _load_dataset("step_function_dataset.npz")
    tree = DecisionTreeLearner(leaf_size=1, task=TASK_REGRESSION)
    linear = LinearRegressionLearner()

    tree.add_evidence(data_x, data_y)
    linear.add_evidence(data_x, data_y)

    tree_error = _root_mean_squared_error(data_y, tree.query(data_x))
    linear_error = _root_mean_squared_error(data_y, linear.query(data_x))
    assert tree_error < linear_error


def test_random_forest_returns_labels_and_bounded_confidences() -> None:
    """AC-learn-3."""
    data_x, data_y = _build_three_class_dataset()
    learner = RandomForestLearner(
        leaf_size=5,
        bags=20,
        task=TASK_CLASSIFICATION,
        random_state=numpy.random.default_rng(SEED),
    )

    learner.add_evidence(data_x, data_y)
    labels, confidences = learner.query_with_confidence(data_x)

    assert set(numpy.unique(labels)).issubset({-1.0, 0.0, 1.0})
    assert numpy.all(confidences >= 0.0)
    assert numpy.all(confidences <= 1.0)
    assert float((labels == data_y).mean()) > MINIMUM_TRAINING_ACCURACY


def test_q_learning_learns_the_optimal_action_per_state() -> None:
    """AC-learn-4."""
    states, rewards = _build_reward_world()
    learner = QLearningLearner(
        num_states=STATE_COUNT,
        num_actions=len(ACTION_TO_POSITION),
        random_action_rate=EXPLORING_RANDOM_ACTION_RATE,
        random_action_decay_rate=SLOW_RANDOM_ACTION_DECAY_RATE,
        random_state=numpy.random.default_rng(SEED),
    )

    learner.add_evidence(states, rewards)
    positions = learner.query(numpy.arange(STATE_COUNT).reshape(-1, 1))

    expected_actions = [LONG_ACTION if reward > 0 else SHORT_ACTION for reward in STATE_REWARDS]
    expected_positions = [float(ACTION_TO_POSITION[action]) for action in expected_actions]
    assert list(positions) == expected_positions


def test_untrained_random_forest_refuses_to_query() -> None:
    """AC-learn-5."""
    learner = RandomForestLearner(random_state=numpy.random.default_rng(SEED))

    with pytest.raises(UntrainedLearnerError) as raised:
        learner.query(numpy.zeros((2, 3)))

    assert raised.value.error_code == ERR_LEARNER_NOT_TRAINED


@pytest.mark.parametrize(
    ("learner", "learner_key"),
    [
        (LinearRegressionLearner(), LEARNER_KEY_LINEAR_REGRESSION),
        (DecisionTreeLearner(), LEARNER_KEY_DECISION_TREE),
        (QLearningLearner(random_state=numpy.random.default_rng(SEED)), LEARNER_KEY_Q_LEARNING),
    ],
)
def test_every_untrained_learner_raises(learner: Learner, learner_key: str) -> None:
    with pytest.raises(UntrainedLearnerError) as raised:
        learner.query(numpy.zeros((2, 3)))

    assert raised.value.error_code == ERR_LEARNER_NOT_TRAINED
    assert raised.value.details["learner"] == learner_key


def test_linear_regression_rejects_a_degenerate_design_matrix() -> None:
    learner = LinearRegressionLearner()

    with pytest.raises(DegenerateDesignMatrixError) as raised:
        learner.add_evidence(numpy.zeros((3, 3)), numpy.zeros(3))

    assert raised.value.error_code == ERR_DEGENERATE_DESIGN_MATRIX
    assert raised.value.details["required_rows"] == 4


def test_q_learning_rejects_a_state_outside_its_state_space() -> None:
    learner = QLearningLearner(num_states=STATE_COUNT, random_state=numpy.random.default_rng(SEED))

    with pytest.raises(InvalidStateIndexError) as raised:
        learner.set_state(STATE_COUNT)

    assert raised.value.error_code == ERR_STATE_OUT_OF_RANGE
    assert raised.value.details["num_states"] == STATE_COUNT


def test_registry_serves_the_four_families_and_rejects_an_unknown_key() -> None:
    registry = LearnerRegistry()
    register_builtin_learners(registry)

    keys = {definition.key for definition in registry.all()}
    assert keys == {
        LEARNER_KEY_LINEAR_REGRESSION,
        LEARNER_KEY_DECISION_TREE,
        LEARNER_KEY_RANDOM_FOREST,
        LEARNER_KEY_Q_LEARNING,
    }
    assert registry.get(LEARNER_KEY_Q_LEARNING).requires_discretized_features is True

    with pytest.raises(UnknownLearnerError) as raised:
        registry.get("no_such_learner")

    assert raised.value.error_code == ERR_UNKNOWN_LEARNER
