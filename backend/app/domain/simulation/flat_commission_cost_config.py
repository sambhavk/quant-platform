"""A run's flat-commission cost configuration.

The commission and impact fraction default to the model's own constants, so
a caller that wants the standard cost line names no literal of its own.
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import Field

from app.constants.simulation import (
    FLAT_COMMISSION_DEFAULT,
    FLAT_IMPACT_DEFAULT,
    PARAMETER_IMPACT_FRACTION,
)
from app.domain.simulation.cost_model_config import CostModelConfig

NON_NEGATIVE = Decimal(0)


def default_impact_parameters() -> dict[str, Decimal]:
    return {PARAMETER_IMPACT_FRACTION: FLAT_IMPACT_DEFAULT}


class FlatCommissionCostConfig(CostModelConfig):
    commission: Decimal = Field(default=FLAT_COMMISSION_DEFAULT, ge=NON_NEGATIVE)
    impact_parameters: dict[str, Decimal] = Field(default_factory=default_impact_parameters)
