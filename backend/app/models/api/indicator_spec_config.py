"""One indicator as a strategy config names it (S-6.9, S-6.10, S-25.2 G-1).

The entry names a stored indicator configuration rather than carrying its own
parameter choices: an indicator has exactly one configuration in force at a
time and it lives in the registry, so a strategy that set its own would be a
second place a window could be changed.

The configuration's values are still copied onto the version in
`resolved_parameters` when it is saved. That is what keeps a version
reproducible after the registry moves on, and the id is what tells the UI
which registry version it is pinned to.

`indicator_config_id` is optional on the way in and concrete once stored. A
request leaves it out and the version adopts whatever configuration is active
at save time (decision D-B), which is the only thing the builder screens
offer; a stored document always carries the id that was adopted, so what a
saved version used can never be re-resolved later.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class IndicatorSpecConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    indicator_key: str = Field(min_length=1)
    column_name: str = Field(min_length=1)
    indicator_config_id: int | None = Field(default=None, gt=0)
