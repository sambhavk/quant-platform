"""Score one fitted candidate on the validation period (S-6.22, A-9, D-17).

The objective is a strategy metric over the validation period, not the
learner's label error: a model that predicts labels well and trades badly is
not the model to pick, and the only way to know which is which is to run the
strategy. The metric key is a MetricRegistry key, so every registered metric
is a legal objective without a branch.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.labeling.feature_discretizer import FeatureDiscretizer
from app.domain.learners.learner import Learner
from app.domain.learners.learner_definition import LearnerDefinition
from app.models.api.label_thresholds import LabelThresholds
from app.models.api.period_inputs import PeriodInputs
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.models.api.strategy_version_view import StrategyVersionView
from app.services.period_runner import PeriodRunner
from app.services.strategy_factory import StrategyFactory


@dataclass(frozen=True, slots=True)
class ScoringPlan:
    """Everything that is the same for every trial of one search, so the loop
    varies only the learner."""

    view: StrategyVersionView
    definition: LearnerDefinition
    inputs: PeriodInputs
    starting_capital: Decimal
    discretizer: FeatureDiscretizer | None = None
    label_thresholds: LabelThresholds | None = None


class ValidationScorer:
    def __init__(
        self,
        period_runner: PeriodRunner,
        strategy_factory: StrategyFactory,
        objective_key: str,
    ) -> None:
        self._period_runner = period_runner
        self._strategy_factory = strategy_factory
        self._objective_key = objective_key

    @property
    def objective_key(self) -> str:
        return self._objective_key

    def prepare(
        self,
        view: StrategyVersionView,
        start_date: date,
        end_date: date,
        indicator_specs: tuple[ResolvedIndicatorSpec, ...],
    ) -> PeriodInputs:
        """Built once per search: every trial scores on the same frames."""
        return self._period_runner.prepare(view, start_date, end_date, indicator_specs)

    def score(self, learner: Learner, plan: ScoringPlan) -> float:
        strategy = self._strategy_factory.create(
            plan.view.kind,
            plan.view.config,
            learner=learner,
            learner_definition=plan.definition,
            discretizer=plan.discretizer,
            label_thresholds=plan.label_thresholds,
        )
        return self._period_runner.score(
            strategy=strategy,
            view=plan.view,
            inputs=plan.inputs,
            starting_capital=plan.starting_capital,
            objective_key=self._objective_key,
        )
