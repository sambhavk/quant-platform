"""One impact model's catalog entry (S-24.12).

parameters is what GET /api/catalog/cost-models publishes and what the
factory validates a run's overrides against, so a new impact model is
selectable without an API change.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.domain.indicators.parameter_spec import ParameterSpec
from app.domain.simulation.impact_model import ImpactModel


@dataclass(frozen=True, slots=True)
class ImpactModelDefinition:
    key: str
    label: str
    factory: Callable[..., ImpactModel]
    parameters: tuple[ParameterSpec, ...]
