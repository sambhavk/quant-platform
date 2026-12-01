"""What POST /api/strategies/{id}/versions/{version_id}/search accepts
(S-8.5). The objective defaults to the platform's, so the body may be empty.

`search_key` names which of the family's methods to run - the Search tab
offers the family's own grid and "None - use the learner values". Omitted, the
family's own method runs, which is what every caller before S-25.2 G-5 got.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objective_key: str | None = Field(default=None, min_length=1)
    search_key: str | None = Field(default=None, min_length=1)
    idempotency_key: str | None = Field(default=None, min_length=1)
