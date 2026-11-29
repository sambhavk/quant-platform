"""Build the Strategy a stored version describes (S-6.9).

It lives in app/services rather than app/domain because it reads the ORM
version row and the trained-model record; the registry, the definitions and
the builders stay in app/domain, which keeps the numerical half free of
persistence. Nothing here branches on `kind`: the registry resolves the
definition and the definition's own builder does the work (S-24.11).
"""

from __future__ import annotations

from typing import Any

from app.domain.labeling.feature_discretizer import FeatureDiscretizer
from app.domain.learners.learner import Learner
from app.domain.learners.learner_definition import LearnerDefinition
from app.domain.strategies.rule_evaluator import RuleEvaluator
from app.domain.strategies.strategy import Strategy
from app.domain.strategies.strategy_build_context import StrategyBuildContext
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.models.api.label_thresholds import LabelThresholds


class StrategyFactory:
    def __init__(self, registry: StrategyKindRegistry, rule_evaluator: RuleEvaluator) -> None:
        self._registry = registry
        self._rule_evaluator = rule_evaluator

    def create(
        self,
        kind: str,
        config: dict[str, Any],
        learner: Learner | None = None,
        learner_definition: LearnerDefinition | None = None,
        discretizer: FeatureDiscretizer | None = None,
        label_thresholds: LabelThresholds | None = None,
    ) -> Strategy:
        definition = self._registry.get(kind)
        context = StrategyBuildContext(
            config=config,
            rule_evaluator=self._rule_evaluator,
            learner=learner,
            learner_definition=learner_definition,
            discretizer=discretizer,
            label_thresholds=label_thresholds,
        )
        return definition.builder(context)

    def requires_training(self, kind: str) -> bool:
        return self._registry.get(kind).requires_training
