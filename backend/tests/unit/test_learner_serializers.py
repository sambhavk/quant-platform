"""S-6.17's serializers. Every case is a round trip: fit, serialize, restore,
and require the restored learner's query output to be identical to the
original's. A weaker assertion - that the state dictionaries match - would pass
for a serializer that stored the right arrays and rebuilt the wrong learner.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.constants.learners import (
    LEARNER_KEY_DECISION_TREE,
    LEARNER_KEY_LINEAR_REGRESSION,
    LEARNER_KEY_Q_LEARNING,
    LEARNER_KEY_RANDOM_FOREST,
    LEARNER_KEYS,
    TASK_CLASSIFICATION,
)
from app.domain.learners.builtin_serializers import register_builtin_serializers
from app.domain.learners.decision_tree_learner import DecisionTreeLearner
from app.domain.learners.learner_serializer_registry import LearnerSerializerRegistry
from app.domain.learners.linear_regression_learner import LinearRegressionLearner
from app.domain.learners.q_learning_learner import QLearningLearner
from app.domain.learners.random_forest_learner import RandomForestLearner
from app.exceptions.learner_serializer_missing_error import LearnerSerializerMissingError
from app.exceptions.untrained_learner_error import UntrainedLearnerError

SEED = 20260101
ROW_COUNT = 120
FEATURE_COUNT = 3
LEAF_SIZE = 4
BAGS = 6
NUM_STATES = 12
NUM_ACTIONS = 3
ALPHA = 0.3
GAMMA = 0.8
TRAINING_EPOCHS = 5
UNREGISTERED_KEY = "gradient_boosting"
NO_PARAMETERS: dict[str, object] = {}


@pytest.fixture
def registry() -> LearnerSerializerRegistry:
    registry = LearnerSerializerRegistry()
    register_builtin_serializers(registry)
    return registry


def classification_dataset() -> tuple[np.ndarray, np.ndarray]:
    generator = np.random.default_rng(SEED)
    data_x = generator.normal(size=(ROW_COUNT, FEATURE_COUNT))
    signal = data_x[:, 0] - data_x[:, 1]
    data_y = np.sign(np.round(signal, 1))
    return data_x, data_y


def state_dataset() -> tuple[np.ndarray, np.ndarray]:
    generator = np.random.default_rng(SEED)
    states = generator.integers(0, NUM_STATES, size=ROW_COUNT).reshape(-1, 1)
    rewards = generator.normal(scale=0.01, size=ROW_COUNT)
    return states.astype(float), rewards


def test_the_registry_holds_a_serializer_for_every_learner_family(
    registry: LearnerSerializerRegistry,
) -> None:
    """S-24.5: a family without a serializer cannot be persisted, so the two
    registries must agree key for key."""
    assert {serializer.learner_key for serializer in registry.all()} == set(LEARNER_KEYS)


def test_an_unregistered_family_is_refused(registry: LearnerSerializerRegistry) -> None:
    with pytest.raises(LearnerSerializerMissingError) as raised:
        registry.get(UNREGISTERED_KEY)

    assert raised.value.error_code == "ERR_LEARNER_SERIALIZER_MISSING"
    assert raised.value.details["learner_key"] == UNREGISTERED_KEY


def test_linear_regression_round_trips_its_coefficients(
    registry: LearnerSerializerRegistry,
) -> None:
    data_x, data_y = classification_dataset()
    learner = LinearRegressionLearner()
    learner.add_evidence(data_x, data_y)
    serializer = registry.get(LEARNER_KEY_LINEAR_REGRESSION)

    state = serializer.to_state(learner)
    restored = serializer.from_state(state, NO_PARAMETERS)

    assert set(state) == {"coefficients"}
    np.testing.assert_array_equal(restored.query(data_x), learner.query(data_x))


def test_decision_tree_round_trips_its_tree_leaf_size_and_task(
    registry: LearnerSerializerRegistry,
) -> None:
    data_x, data_y = classification_dataset()
    learner = DecisionTreeLearner(leaf_size=LEAF_SIZE, task=TASK_CLASSIFICATION)
    learner.add_evidence(data_x, data_y)
    serializer = registry.get(LEARNER_KEY_DECISION_TREE)

    restored = serializer.from_state(serializer.to_state(learner), NO_PARAMETERS)

    assert restored.leaf_size == LEAF_SIZE
    assert restored.task == TASK_CLASSIFICATION
    np.testing.assert_array_equal(restored.query(data_x), learner.query(data_x))


def test_random_forest_round_trips_every_bag(registry: LearnerSerializerRegistry) -> None:
    """The bags are stored one array each, so a restored ensemble votes with
    the same trees in the same order."""
    data_x, data_y = classification_dataset()
    learner = RandomForestLearner(
        leaf_size=LEAF_SIZE, bags=BAGS, random_state=np.random.default_rng(SEED)
    )
    learner.add_evidence(data_x, data_y)
    serializer = registry.get(LEARNER_KEY_RANDOM_FOREST)

    state = serializer.to_state(learner)
    restored = serializer.from_state(state, NO_PARAMETERS)

    assert int(state["bags"].item()) == BAGS
    assert len(restored.fitted_trees) == BAGS
    np.testing.assert_array_equal(restored.query(data_x), learner.query(data_x))
    original_predictions, original_confidence = learner.query_with_confidence(data_x)
    restored_predictions, restored_confidence = restored.query_with_confidence(data_x)
    np.testing.assert_array_equal(restored_predictions, original_predictions)
    np.testing.assert_array_equal(restored_confidence, original_confidence)


def test_q_learning_round_trips_the_table_and_every_scalar(
    registry: LearnerSerializerRegistry,
) -> None:
    states, rewards = state_dataset()
    learner = QLearningLearner(
        num_states=NUM_STATES,
        num_actions=NUM_ACTIONS,
        alpha=ALPHA,
        gamma=GAMMA,
        training_epochs=TRAINING_EPOCHS,
        random_state=np.random.default_rng(SEED),
    )
    learner.add_evidence(states, rewards)
    serializer = registry.get(LEARNER_KEY_Q_LEARNING)

    restored = serializer.from_state(serializer.to_state(learner), NO_PARAMETERS)

    assert (restored.num_states, restored.num_actions) == (NUM_STATES, NUM_ACTIONS)
    assert (restored.alpha, restored.gamma) == (ALPHA, GAMMA)
    assert restored.training_epochs == TRAINING_EPOCHS
    np.testing.assert_array_equal(restored.fitted_q_table, learner.fitted_q_table)
    np.testing.assert_array_equal(restored.query(states), learner.query(states))


def test_an_unfitted_learner_cannot_be_serialized(registry: LearnerSerializerRegistry) -> None:
    """The read seam is the trained-state guard, so serializing an untrained
    learner fails here rather than writing an empty artifact."""
    serializer = registry.get(LEARNER_KEY_LINEAR_REGRESSION)

    with pytest.raises(UntrainedLearnerError):
        serializer.to_state(LinearRegressionLearner())
