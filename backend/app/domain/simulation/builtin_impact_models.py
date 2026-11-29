"""The single call site that populates ImpactModelRegistry. A size-aware or
spread-aware model is one import and one register call here (S-24.12)."""

from __future__ import annotations

from app.constants.simulation import (
    DEFAULT_IMPACT_FRACTION,
    IMPACT_MODEL_KEY_PROPORTIONAL,
    IMPACT_MODEL_LABEL_PROPORTIONAL,
    MAXIMUM_IMPACT_FRACTION,
    MINIMUM_IMPACT_FRACTION,
    PARAMETER_IMPACT_FRACTION,
    PARAMETER_IMPACT_FRACTION_LABEL,
)
from app.domain.indicators.parameter_spec import KIND_FLOAT, ParameterSpec
from app.domain.simulation.impact_model_definition import ImpactModelDefinition
from app.domain.simulation.impact_model_registry import ImpactModelRegistry
from app.domain.simulation.proportional_impact_model import ProportionalImpactModel

IMPACT_FRACTION_PARAMETER = ParameterSpec(
    name=PARAMETER_IMPACT_FRACTION,
    label=PARAMETER_IMPACT_FRACTION_LABEL,
    kind=KIND_FLOAT,
    default=float(DEFAULT_IMPACT_FRACTION),
    minimum=MINIMUM_IMPACT_FRACTION,
    maximum=MAXIMUM_IMPACT_FRACTION,
)


def register_builtin_impact_models(registry: ImpactModelRegistry) -> None:
    registry.register(
        ImpactModelDefinition(
            key=IMPACT_MODEL_KEY_PROPORTIONAL,
            label=IMPACT_MODEL_LABEL_PROPORTIONAL,
            factory=ProportionalImpactModel,
            parameters=(IMPACT_FRACTION_PARAMETER,),
        )
    )
