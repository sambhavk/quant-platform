"""One strategy version as the list and detail endpoints show it, and as the
write repository is handed it (S-7.5, S-8.5).

The same record travels in both directions: a caller building a version leaves
`id`, `strategy_id` and `version_number` unset, because the repository assigns
the identity and the next number inside its transaction; a reader receives them
filled in. Versions are never updated, so there is no third shape for an edit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Final

# 2 since S-25.2 G-1: an indicator entry names a stored indicator
# configuration by id instead of carrying its own parameter choices.
DEFAULT_CONFIG_SCHEMA_VERSION: Final = 2


@dataclass(frozen=True, slots=True)
class StrategyVersionSummary:
    config: dict[str, Any]
    resolved_parameters: dict[str, Any]
    seed: int
    allow_short: bool = False
    config_schema_version: int = DEFAULT_CONFIG_SCHEMA_VERSION
    training_start: date | None = None
    training_end: date | None = None
    validation_start: date | None = None
    validation_end: date | None = None
    id: int | None = None
    strategy_id: int | None = None
    version_number: int | None = None
    created_at: datetime | None = None
