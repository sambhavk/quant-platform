"""What one symbol sync did."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class SymbolSyncResult:
    symbol: str
    bars_inserted: int
    bars_updated: int
    first_date: date | None
    last_date: date | None
    missing_trading_days: int
    # True when the vendor returned no row at all for the window, which is
    # how the job reports "nothing to fetch" without a new job status.
    # Distinct from missing_trading_days, which counts sessions the vendor
    # skipped inside a window it did answer.
    is_vendor_empty: bool = False
