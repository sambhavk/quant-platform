"""What POST /api/market-data/calendar/sync accepts (S-8.2)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class CalendarSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: date
    end_date: date
