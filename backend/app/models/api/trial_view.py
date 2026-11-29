"""One search trial as a reader sees it (S-8.8).

TrialResult is what the search service produces and carries no identity or
timing, because neither exists until the row is written. This is the stored
row: the identifier a confirmation names, plus the two measured fields the
trial table shows.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.models.api.trial_result import TrialResult


@dataclass(frozen=True, slots=True)
class TrialView:
    id: int
    search_run_id: int
    result: TrialResult
    fit_seconds: Decimal
    epochs_used: int | None = None
