"""The `parameter_choices` surface of a strategy body (S-8.5, R-6).

One mapping per parameterized owner: the indicators by their own keys, the
learner, and the label builder. Every value is a ParameterChoice, so a body
carrying mode "auto" is rejected by the schema naming the field rather than by
a hand-written branch (D-6).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.api.parameter_choice import ParameterChoice


class ParameterChoiceSet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    indicators: dict[str, dict[str, ParameterChoice]] = Field(default_factory=dict)
    learner: dict[str, ParameterChoice] = Field(default_factory=dict)
    label: dict[str, ParameterChoice] = Field(default_factory=dict)
