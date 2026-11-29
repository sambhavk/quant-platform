"""The single call site that populates LearnerRegistry. A fifth model family is
one import and one register call here, and no edit anywhere else (S-24.5)."""

from __future__ import annotations

from app.constants.learners import (
    DEFAULT_ALPHA,
    DEFAULT_BAGS,
    DEFAULT_DYNA,
    DEFAULT_GAMMA,
    DEFAULT_LEAF_SIZE,
    DEFAULT_RANDOM_ACTION_DECAY_RATE,
    DEFAULT_RANDOM_ACTION_RATE,
    LABEL_KIND_CLASS,
    LABEL_KIND_REWARD,
    LEARNER_KEY_DECISION_TREE,
    LEARNER_KEY_LINEAR_REGRESSION,
    LEARNER_KEY_Q_LEARNING,
    LEARNER_KEY_RANDOM_FOREST,
    LEARNER_LABEL_DECISION_TREE,
    LEARNER_LABEL_LINEAR_REGRESSION,
    LEARNER_LABEL_Q_LEARNING,
    LEARNER_LABEL_RANDOM_FOREST,
    MAXIMUM_BAGS,
    MAXIMUM_DYNA,
    MAXIMUM_LEAF_SIZE,
    MAXIMUM_RATE,
    MINIMUM_BAGS,
    MINIMUM_DYNA,
    MINIMUM_LEAF_SIZE,
    MINIMUM_RATE,
)
from app.domain.indicators.parameter_spec import KIND_FLOAT, KIND_INT, ParameterSpec
from app.domain.learners.decision_tree_learner import DecisionTreeLearner
from app.domain.learners.learner_definition import LearnerDefinition
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.learners.linear_regression_learner import LinearRegressionLearner
from app.domain.learners.q_learning_learner import QLearningLearner
from app.domain.learners.random_forest_learner import RandomForestLearner

LEAF_SIZE_PARAMETER = ParameterSpec(
    name="leaf_size",
    label="Leaf size",
    kind=KIND_INT,
    default=DEFAULT_LEAF_SIZE,
    minimum=MINIMUM_LEAF_SIZE,
    maximum=MAXIMUM_LEAF_SIZE,
)
BAGS_PARAMETER = ParameterSpec(
    name="bags",
    label="Bags",
    kind=KIND_INT,
    default=DEFAULT_BAGS,
    minimum=MINIMUM_BAGS,
    maximum=MAXIMUM_BAGS,
)
ALPHA_PARAMETER = ParameterSpec(
    name="alpha",
    label="Learning rate",
    kind=KIND_FLOAT,
    default=DEFAULT_ALPHA,
    minimum=MINIMUM_RATE,
    maximum=MAXIMUM_RATE,
)
GAMMA_PARAMETER = ParameterSpec(
    name="gamma",
    label="Discount rate",
    kind=KIND_FLOAT,
    default=DEFAULT_GAMMA,
    minimum=MINIMUM_RATE,
    maximum=MAXIMUM_RATE,
)
RANDOM_ACTION_RATE_PARAMETER = ParameterSpec(
    name="random_action_rate",
    label="Random action rate",
    kind=KIND_FLOAT,
    default=DEFAULT_RANDOM_ACTION_RATE,
    minimum=MINIMUM_RATE,
    maximum=MAXIMUM_RATE,
)
RANDOM_ACTION_DECAY_RATE_PARAMETER = ParameterSpec(
    name="random_action_decay_rate",
    label="Random action decay rate",
    kind=KIND_FLOAT,
    default=DEFAULT_RANDOM_ACTION_DECAY_RATE,
    minimum=MINIMUM_RATE,
    maximum=MAXIMUM_RATE,
)
DYNA_PARAMETER = ParameterSpec(
    name="dyna",
    label="Dyna replays per step",
    kind=KIND_INT,
    default=DEFAULT_DYNA,
    minimum=MINIMUM_DYNA,
    maximum=MAXIMUM_DYNA,
)


def register_builtin_learners(registry: LearnerRegistry) -> None:
    registry.register(
        LearnerDefinition(
            key=LEARNER_KEY_LINEAR_REGRESSION,
            label=LEARNER_LABEL_LINEAR_REGRESSION,
            factory=LinearRegressionLearner,
            parameters=(),
            requires_discretized_features=False,
            label_kind=LABEL_KIND_CLASS,
        )
    )
    registry.register(
        LearnerDefinition(
            key=LEARNER_KEY_DECISION_TREE,
            label=LEARNER_LABEL_DECISION_TREE,
            factory=DecisionTreeLearner,
            parameters=(LEAF_SIZE_PARAMETER,),
            requires_discretized_features=False,
            label_kind=LABEL_KIND_CLASS,
        )
    )
    registry.register(
        LearnerDefinition(
            key=LEARNER_KEY_RANDOM_FOREST,
            label=LEARNER_LABEL_RANDOM_FOREST,
            factory=RandomForestLearner,
            parameters=(LEAF_SIZE_PARAMETER, BAGS_PARAMETER),
            requires_discretized_features=False,
            label_kind=LABEL_KIND_CLASS,
        )
    )
    registry.register(
        LearnerDefinition(
            key=LEARNER_KEY_Q_LEARNING,
            label=LEARNER_LABEL_Q_LEARNING,
            factory=QLearningLearner,
            parameters=(
                ALPHA_PARAMETER,
                GAMMA_PARAMETER,
                RANDOM_ACTION_RATE_PARAMETER,
                RANDOM_ACTION_DECAY_RATE_PARAMETER,
                DYNA_PARAMETER,
            ),
            requires_discretized_features=True,
            label_kind=LABEL_KIND_REWARD,
        )
    )
