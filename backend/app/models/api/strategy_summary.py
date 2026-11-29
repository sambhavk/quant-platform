"""One strategy as the list and detail endpoints show it, and as the write
repository is handed it (S-7.5, S-8.5).

`versions` is empty for a list row and carries the strategy's versions, newest
first, for a detail row, so the list and the detail endpoints project one
record rather than two that can drift apart. `symbol` and `exchange_key` come
from the join and are unset on a record a caller is creating.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.models.api.strategy_version_summary import StrategyVersionSummary


@dataclass(frozen=True, slots=True)
class StrategySummary:
    name: str
    kind: str
    symbol_id: int
    description: str | None = None
    symbol: str | None = None
    exchange_key: str | None = None
    id: int | None = None
    current_version_id: int | None = None
    archived_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    versions: tuple[StrategyVersionSummary, ...] = field(default_factory=tuple)
