"""The bar-fetch job's payload (S-6.18).

A handler declares its payload model and the worker validates the stored
payload against it before the handler runs, so a malformed payload fails with
a named field rather than inside the work.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class BarFetchPayload(BaseModel):
    """Calendar sync and symbol sync share one job type, because they are the
    same vendor fetch over the same window and S-24.17 fixes the job-type set
    at four. A calendar-only sync carries no symbol ids."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    start_date: date
    end_date: date
    symbol_ids: list[int] = Field(default_factory=list)
    sync_calendar: bool = False
