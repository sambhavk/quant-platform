"""One period of a split, as the Periods tab draws it (S-25.2 G-4)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class PeriodWindowResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: date
    end_date: date
    session_count: int
