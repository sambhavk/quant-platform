"""One row of the Tickers table (S-8.2, S-25.2 G-3).

Separate from `SymbolResponse` rather than the same model with more fields:
the list prints aggregates that a single-symbol read has no reason to compute,
and a resolve answering `bar_count: 0` for a symbol with ten years of history
would be worse than not answering at all.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.models.api.bar_coverage import BarCoverage
from app.models.api.symbol_record import SymbolRecord

NO_BARS = 0
NO_STRATEGIES = 0


class SymbolSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    symbol: str
    vendor_symbol: str
    exchange: str
    vendor_key: str
    instrument_kind: str
    is_active: bool
    name: str | None = None
    listed_on: date | None = None
    first_bar_date: date | None = None
    last_bar_date: date | None = None
    bar_count: int = NO_BARS
    used_by_strategy_count: int = NO_STRATEGIES
    last_used_at: datetime | None = None

    @classmethod
    def from_record(
        cls,
        record: SymbolRecord,
        coverage: BarCoverage | None,
        used_by_strategy_count: int,
    ) -> SymbolSummaryResponse:
        """`coverage` is None for a symbol with no bars at all, which is the
        normal state of a ticker just resolved into the universe."""
        return cls(
            id=record.id or 0,
            symbol=record.symbol,
            vendor_symbol=record.vendor_symbol,
            exchange=record.exchange_key,
            vendor_key=record.vendor_key,
            instrument_kind=record.instrument_kind,
            is_active=record.is_active,
            name=record.name,
            listed_on=record.listed_on,
            first_bar_date=None if coverage is None else coverage.first_date,
            last_bar_date=None if coverage is None else coverage.last_date,
            bar_count=NO_BARS if coverage is None else coverage.bar_count,
            used_by_strategy_count=used_by_strategy_count,
            last_used_at=record.last_used_at,
        )
