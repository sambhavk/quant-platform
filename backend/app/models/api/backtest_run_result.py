"""What one backtest request produced (S-6.16): one run group, one row per
period that was run."""

from __future__ import annotations

import uuid
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BacktestRunResult:
    run_group_id: uuid.UUID
    run_ids: tuple[int, ...]
    periods: tuple[str, ...]
