"""The hyperparameter-search job's payload (S-6.18)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class HyperparameterSearchPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy_version_id: int
    objective_key: str | None = None
    search_key: str | None = None
    seed: int | None = None
