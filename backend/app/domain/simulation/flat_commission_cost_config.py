"""A run's flat-commission cost configuration (S-6.12).

The defaults are the ML4T parity numbers, so the parity case names no
literal of its own (AC-sim-5).
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import Field

from app.constants.simulation import (
    FLAT_COMMISSION_ML4T,
    FLAT_IMPACT_ML4T,
    PARAMETER_IMPACT_FRACTION,
)
from app.domain.simulation.cost_model_config import CostModelConfig

NON_NEGATIVE = Decimal(0)


def ml4t_impact_parameters() -> dict[str, Decimal]:
    return {PARAMETER_IMPACT_FRACTION: FLAT_IMPACT_ML4T}


class FlatCommissionCostConfig(CostModelConfig):
    commission: Decimal = Field(default=FLAT_COMMISSION_ML4T, ge=NON_NEGATIVE)
    impact_parameters: dict[str, Decimal] = Field(default_factory=ml4t_impact_parameters)
