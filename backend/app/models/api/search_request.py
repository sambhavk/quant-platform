"""What POST /api/strategies/{id}/versions/{version_id}/search accepts
(S-8.5). The objective defaults to the platform's, so the body may be empty."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objective_key: str | None = Field(default=None, min_length=1)
    idempotency_key: str | None = Field(default=None, min_length=1)
