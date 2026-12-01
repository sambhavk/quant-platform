"""What POST /api/market-data/plan returns (S-25.2 G-2).

One read answers all three captions the locked screens print: the plot's
"247 sessions drawn - 56 fetched when you pressed Plot this span, reaching
back to 2024-01-10 to cover 34 sessions of warmup", and both run forms' count
of sessions in the range that are not held yet.

The counts are deliberately about two different spans, because the caption is:
`session_count` is the requested window, which is what gets drawn, while
`held_count` and `missing_count` cover the warmup-extended fetch span, which
is what a job would have to go and get. A plot needs the warmup bars stored
even though it never draws them.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class BarFetchPlanResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str
    timeframe: str
    requested_start: date
    requested_end: date
    warmup_bars: int
    fetch_start: date
    session_count: int
    held_count: int
    missing_count: int
    is_fetch_required: bool
