"""The single call site that populates StrategyKindRegistry (S-24.11)."""

from __future__ import annotations

from app.constants.strategies import STRATEGY_KIND_MANUAL, STRATEGY_KIND_ML
from app.domain.strategies.manual_rule_strategy import ManualRuleStrategy
from app.domain.strategies.ml_strategy import MLStrategy
from app.domain.strategies.strategy import Strategy
from app.domain.strategies.strategy_build_context import StrategyBuildContext
from app.domain.strategies.strategy_kind_definition import StrategyKindDefinition
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.exceptions.discretizer_required_error import DiscretizerRequiredError
from app.exceptions.untrained_learner_error import UntrainedLearnerError
from app.models.api.manual_rule_config import ManualRuleConfig
from app.models.api.ml_strategy_config import MLStrategyConfig

MANUAL_LABEL = "Manual rules"
ML_LABEL = "Machine learning"


def build_manual_strategy(context: StrategyBuildContext) -> Strategy:
    if context.rule_evaluator is None:
        raise DiscretizerRequiredError(details={"reason": "rule_evaluator_missing"})
    return ManualRuleStrategy(
        ManualRuleConfig.model_validate(context.config), context.rule_evaluator
    )


def build_ml_strategy(context: StrategyBuildContext) -> Strategy:
    if context.learner is None or context.learner_definition is None:
        raise UntrainedLearnerError(details={"reason": "no_trained_model_for_version"})
    return MLStrategy(
        config=MLStrategyConfig.model_validate(context.config),
        learner=context.learner,
        learner_definition=context.learner_definition,
        discretizer=context.discretizer,
        label_thresholds=context.label_thresholds,
    )


def register_builtin_strategy_kinds(registry: StrategyKindRegistry) -> None:
    registry.register(
        StrategyKindDefinition(
            key=STRATEGY_KIND_MANUAL,
            label=MANUAL_LABEL,
            config_model=ManualRuleConfig,
            builder=build_manual_strategy,
            requires_training=False,
        )
    )
    registry.register(
        StrategyKindDefinition(
            key=STRATEGY_KIND_ML,
            label=ML_LABEL,
            config_model=MLStrategyConfig,
            builder=build_ml_strategy,
            requires_training=True,
        )
    )
