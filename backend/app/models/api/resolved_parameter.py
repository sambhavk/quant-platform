"""One parameter's concrete value and where it came from (S-6.8).

provenance is a Literal rather than a boolean precisely so a later phase can
add "auto" without changing the meaning of a stored record (S-24.9).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

Provenance = Literal["manual", "default"]
PROVENANCE_MANUAL: Provenance = "manual"
PROVENANCE_DEFAULT: Provenance = "default"


class ResolvedParameter(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    value: int | float | str
    provenance: Provenance
