"""One parameter's concrete value and where it came from (S-6.8).

provenance is a Literal rather than a boolean precisely so a later phase can
add "auto" without changing the meaning of a stored record (S-24.9).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

Provenance = Literal["manual", "default", "registry"]
PROVENANCE_MANUAL: Provenance = "manual"
PROVENANCE_DEFAULT: Provenance = "default"
# S-25.2 G-1: an indicator's value was copied from the stored indicator
# configuration the version pinned, not chosen in the strategy body.
PROVENANCE_REGISTRY: Provenance = "registry"


class ResolvedParameter(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    value: int | float | str
    provenance: Provenance
