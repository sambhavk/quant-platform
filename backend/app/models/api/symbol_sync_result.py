"""What one symbol sync did (S-6.3)."""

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
