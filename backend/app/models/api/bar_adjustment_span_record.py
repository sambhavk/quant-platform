"""One fetched span's adjustment provenance."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class BarAdjustmentSpanRecord:
    symbol_id: int
    vendor_key: str
    adjustment_basis: str
    span_start_date: date
    span_end_date: date
    fetched_at: datetime
    join_date: date | None
    join_close_before: float | None
    join_close_after: float | None
    is_join_discontinuous: bool
