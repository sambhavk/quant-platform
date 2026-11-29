"""What POST /api/market-data/sync accepts (S-8.2)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

MINIMUM_SYMBOL_COUNT = 1


class MarketDataSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol_ids: list[int] = Field(min_length=MINIMUM_SYMBOL_COUNT)
    start_date: date
    end_date: date
    idempotency_key: str | None = Field(default=None, min_length=1)
