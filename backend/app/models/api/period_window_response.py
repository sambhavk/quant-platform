"""One period of a split, as the Periods tab draws it."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class PeriodWindowResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: date
    end_date: date
    session_count: int
