"""The `parameter_choices` surface of a strategy body (S-8.5, R-6).

One mapping per parameterized owner the strategy itself configures: the
learner and the label builder. Every value is a ParameterChoice, so a body
carrying mode "auto" is rejected by the schema naming the field rather than by
a hand-written branch (D-6).

Indicators are absent since S-25.2 G-1. Their parameters come from the stored
indicator configuration the config entry names, so a strategy body that could
override one would reintroduce the second place a window can be set.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.api.parameter_choice import ParameterChoice


class ParameterChoiceSet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    learner: dict[str, ParameterChoice] = Field(default_factory=dict)
    label: dict[str, ParameterChoice] = Field(default_factory=dict)
