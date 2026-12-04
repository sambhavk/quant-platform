"""What history a symbol holds."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

NO_FILLED_BARS = 0


@dataclass(frozen=True, slots=True)
class BarCoverage:
    first_date: date | None
    last_date: date | None
    bar_count: int
    # How many of those bars are carried rather than fetched. The
    # ingestion marks a session the vendor did not supply with the last real
    # close and sets is_filled, so this is the only way a reader can tell a
    # stored price it can trust from one that was invented to keep the series
    # continuous. Defaulted so a caller that only knows the span - a test
    # fixture, a coverage read written before the column was surfaced - still
    # constructs; the repositories always count it.
    filled_bar_count: int = NO_FILLED_BARS
