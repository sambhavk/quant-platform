"""What POST /api/strategies/{id}/versions accepts (S-8.5): the create body
minus the fields that belong to the strategy rather than to a version."""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.api.parameter_choice_set import ParameterChoiceSet


class StrategyVersionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: dict[str, Any]
    seed: int
    parameter_choices: ParameterChoiceSet = Field(default_factory=ParameterChoiceSet)
    training_start: date | None = None
    training_end: date | None = None
    validation_start: date | None = None
    validation_end: date | None = None
    allow_short: bool = False
