"""The single call site that populates LearnerSerializerRegistry. A fifth model
family registers its serializer here and nowhere else (S-24.5)."""

from __future__ import annotations

from app.domain.learners.learner_serializer_registry import LearnerSerializerRegistry
from app.domain.learners.serializers.decision_tree_serializer import DecisionTreeSerializer
from app.domain.learners.serializers.linear_regression_serializer import (
    LinearRegressionSerializer,
)
from app.domain.learners.serializers.q_learning_serializer import QLearningSerializer
from app.domain.learners.serializers.random_forest_serializer import RandomForestSerializer


def register_builtin_serializers(registry: LearnerSerializerRegistry) -> None:
    registry.register(LinearRegressionSerializer())
    registry.register(DecisionTreeSerializer())
    registry.register(RandomForestSerializer())
    registry.register(QLearningSerializer())
