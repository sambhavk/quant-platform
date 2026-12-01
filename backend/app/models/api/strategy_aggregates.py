"""The counts and flags the Strategies table prints beside each strategy
(S-8.5, S-25.2 G-3).

Separate from `StrategySummary` because that record is also what the write
repository is handed when a strategy is created, and none of these is a
property a caller can set. They are read for a whole page in one query.

`runnability` and `indicator_pin_state` are not here: they are derived from
these facts plus the strategy kind and the active indicator configurations,
which is `StrategyListService`'s job.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

NO_VERSIONS = 0
NO_RUNS = 0


@dataclass(frozen=True, slots=True)
class StrategyAggregates:
    version_count: int = NO_VERSIONS
    latest_version_id: int | None = None
    latest_version_number: int | None = None
    learner_key: str | None = None
    run_count: int = NO_RUNS
    best_sharpe: float | None = None
    changed_at: datetime | None = None
    has_active_model: bool = False
    pinned_indicator_config_ids: tuple[int, ...] = field(default_factory=tuple)
