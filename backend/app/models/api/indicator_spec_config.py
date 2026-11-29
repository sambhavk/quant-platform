"""One indicator as a strategy config names it (S-6.9, S-6.10).

The resolved values are stored beside it on the version in
`resolved_parameters`; this model carries the user's choices, which the
ParameterResolver turns into concrete values before the version is saved.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.api.parameter_choice import ParameterChoice


class IndicatorSpecConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    indicator_key: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    parameter_choices: dict[str, ParameterChoice] = Field(default_factory=dict)
