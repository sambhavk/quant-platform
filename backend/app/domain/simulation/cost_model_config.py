"""The part of a run's cost_model_overrides every cost model shares (S-8.6).

Which impact model a run was charged under, and with which parameters, is a
property of the run rather than of the code, so it is validated here and
recorded with the run.
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.constants.simulation import (
    DEFAULT_IMPACT_FRACTION,
    DEFAULT_IMPACT_MODEL_KEY,
    PARAMETER_IMPACT_FRACTION,
)


def default_impact_parameters() -> dict[str, Decimal]:
    return {PARAMETER_IMPACT_FRACTION: DEFAULT_IMPACT_FRACTION}


class CostModelConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    impact_model_key: str = DEFAULT_IMPACT_MODEL_KEY
    impact_parameters: dict[str, Decimal] = Field(default_factory=default_impact_parameters)
