"""What POST /api/indicators/{indicator_key}/versions accepts (S-25.2 G-1).

The parameters arrive as the same ParameterChoice objects a strategy config
uses, so one ParameterResolver validates every parameterized entity and a
configuration saved here resolves exactly the way a strategy's did before.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.constants.indicators import PLOT_AXES
from app.models.api.parameter_choice import ParameterChoice


class IndicatorConfigCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parameter_choices: dict[str, ParameterChoice] = Field(default_factory=dict)
    plot_axis: str | None = Field(default=None, pattern=f"^({'|'.join(PLOT_AXES)})$")
    reading_note: str | None = None
    caveat_note: str | None = None
