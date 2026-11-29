"""What POST /api/strategies/{id}/versions/{version_id}/fit accepts (S-8.5).

The version is the path's, not the body's, so this is the ModelFitRequest of
S-6.24 without `strategy_version_id`: a body that could name a different
version than the path would be ambiguous about what is being fitted.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.api.parameter_choice import ParameterChoice


class VersionFitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search_run_id: int | None = None
    trial_id: int | None = None
    hyperparameters: dict[str, ParameterChoice] | None = None
    idempotency_key: str | None = Field(default=None, min_length=1)
