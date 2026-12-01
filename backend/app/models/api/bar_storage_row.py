"""How much bar history one symbol holds, as the repository reads it
(S-25.2 G-6).

`estimated_bytes` is exactly that: row count times the average stored row
width, from `pg_column_size`. The screen labels it an estimate, because the
real figure depends on page fill and TOAST and is not worth a table scan.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class BarStorageRow:
    symbol_id: int
    symbol: str
    session_count: int
    estimated_bytes: int
    first_date: date | None = None
    last_date: date | None = None
    used_by_strategy_count: int = 0
