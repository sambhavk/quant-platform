"""What POST /api/strategies accepts (S-8.5).

`config` is an untyped document on purpose: the strategy kind's registered
definition owns its config model, so the router validates the document through
`StrategyKindRegistry.get(kind).config_model` and a third kind needs no change
to this model (S-24.11, R-18).
"""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.api.parameter_choice_set import ParameterChoiceSet


class StrategyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    symbol_id: int
    config: dict[str, Any]
    seed: int
    description: str | None = Field(default=None, min_length=1)
    parameter_choices: ParameterChoiceSet = Field(default_factory=ParameterChoiceSet)
    training_start: date | None = None
    training_end: date | None = None
    validation_start: date | None = None
    validation_end: date | None = None
    allow_short: bool = False
