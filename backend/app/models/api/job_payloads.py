"""The payload model of every job type (S-6.18).

A handler declares its payload model and the worker validates the stored
payload against it before the handler runs, so a malformed payload fails with
a named field rather than inside the work.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class MarketDataSyncPayload(BaseModel):
    """Calendar sync and symbol sync share one job type, because they are the
    same vendor fetch over the same window and S-24.17 fixes the job-type set
    at four. A calendar-only sync carries no symbol ids."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    start_date: date
    end_date: date
    symbol_ids: list[int] = Field(default_factory=list)
    sync_calendar: bool = False


class HyperparameterSearchPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy_version_id: int
    objective_key: str | None = None
    seed: int | None = None


class ModelFitPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy_version_id: int
    search_run_id: int | None = None
    trial_id: int | None = None
    hyperparameters: dict[str, float | int | str] | None = None
    seed: int | None = None
