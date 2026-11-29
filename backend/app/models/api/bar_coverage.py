"""What history a symbol holds (S-6.4)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class BarCoverage:
    first_date: date | None
    last_date: date | None
    bar_count: int
