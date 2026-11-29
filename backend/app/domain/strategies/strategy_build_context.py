"""Everything a strategy builder may need, with nothing persistence-shaped in
it (S-6.9).

A builder receives this record rather than a database row, so app/domain stays
free of the ORM and a strategy kind is constructible in a unit test from
literals.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.domain.labeling.feature_discretizer import FeatureDiscretizer
from app.domain.learners.learner import Learner
from app.domain.learners.learner_definition import LearnerDefinition
from app.domain.strategies.rule_evaluator import RuleEvaluator
from app.models.api.label_thresholds import LabelThresholds


@dataclass(frozen=True, slots=True)
class StrategyBuildContext:
    config: dict[str, Any]
    rule_evaluator: RuleEvaluator | None = None
    learner: Learner | None = None
    learner_definition: LearnerDefinition | None = None
    discretizer: FeatureDiscretizer | None = None
    label_thresholds: LabelThresholds | None = None
