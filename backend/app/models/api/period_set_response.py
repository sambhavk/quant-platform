"""What POST /api/market-data/periods returns (S-25.2 G-4).

Every number the Periods tab draws, in one read: the three windows to scale
with their session counts, and the purge gap that separates them, which is why
the three counts do not add up to the window's own session count.

The windows come back validated, so a split this endpoint returned is a split
`POST /api/strategies/{id}/versions` will accept: the preview and the create
path ask the same `WindowValidator`.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.api.period_window_response import PeriodWindowResponse


class PeriodSetResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str
    timeframe: str
    start_date: date
    end_date: date
    split_key: str
    purge_trading_days: int
    session_count: int
    training: PeriodWindowResponse
    validation: PeriodWindowResponse
    test: PeriodWindowResponse
