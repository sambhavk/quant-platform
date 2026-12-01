"""What a confirmed fit was asked for (S-6.24).

Exactly one source of hyperparameters: a confirmed trial, or an explicit
mapping. Neither and both are refused, because the request would otherwise be
ambiguous about what is being fitted.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.constants.search import FITTED_ON_TRAINING_AND_VALIDATION
from app.models.api.fitted_on_value import FittedOnValue
from app.models.api.parameter_choice import ParameterChoice


class ModelFitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy_version_id: int
    search_run_id: int | None = None
    trial_id: int | None = None
    hyperparameters: dict[str, ParameterChoice] | None = None
    fitted_on: FittedOnValue = FITTED_ON_TRAINING_AND_VALIDATION
    idempotency_key: str | None = Field(default=None, min_length=1)
