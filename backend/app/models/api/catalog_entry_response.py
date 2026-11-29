"""One registry member as the catalog serves it (S-8.3).

`extra` carries the per-registry fields rather than a response model per
registry, which is what lets one generic router expose every registry and the
frontend render an entity it has never seen (R-18, AC-ext-5).
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class ParameterSpecResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    label: str
    kind: str
    default: int | float | str
    minimum: int | float | None = None
    maximum: int | float | None = None
    allowed_values: list[str] | None = None
    warmup_contribution: str | None = None


class CatalogEntryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    label: str
    parameters: list[ParameterSpecResponse] = []
    extra: dict[str, Any] = {}
