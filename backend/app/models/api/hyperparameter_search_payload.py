"""The hyperparameter-search job's payload (S-6.18)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class HyperparameterSearchPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy_version_id: int
    objective_key: str | None = None
    search_key: str | None = None
    # The grid the request was validated against rather than the one it sent:
    # the worker binds what the API already refused or accepted, so a search
    # replayed from its payload enumerates the same candidates.
    candidate_grid: dict[str, list[int | float]] | None = None
    seed: int | None = None
