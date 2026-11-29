"""What a request may say about one parameter (S-6.8).

`mode` is a one-member Literal, so a body carrying "auto" is rejected by
Pydantic as ERR_VALIDATION naming the field, rather than by a hand-written
branch. Objective-based optimization is deferred (D-6, S-6.8d); when it
arrives, "auto" becomes a second member here and nothing else changes shape.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

ParameterMode = Literal["manual"]
PARAMETER_MODE_MANUAL: ParameterMode = "manual"


class ParameterChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mode: ParameterMode = PARAMETER_MODE_MANUAL
    value: int | float | str
