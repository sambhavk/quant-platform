"""One learner family's catalog entry (S-6.6.7).

The definition is what the catalog endpoint serves and what the fit service
constructs through, so adding a family needs no change to either (S-24.5).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from app.domain.indicators.parameter_spec import ParameterSpec
from app.domain.learners.learner import Learner

LabelKind = Literal["class", "reward"]


@dataclass(frozen=True, slots=True)
class LearnerDefinition:
    key: str
    label: str
    factory: Callable[..., Learner]
    parameters: tuple[ParameterSpec, ...]
    requires_discretized_features: bool
    label_kind: LabelKind
