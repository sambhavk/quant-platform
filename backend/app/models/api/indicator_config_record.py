"""One stored indicator configuration as the repository returns it
(S-25.2 G-1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

UNASSIGNED_INDICATOR_CONFIG_ID = 0


@dataclass(frozen=True, slots=True)
class IndicatorConfigRecord:
    indicator_key: str
    version_number: int
    parameters: dict[str, Any]
    plot_axis: str
    warmup_bars: int
    is_active: bool
    id: int = UNASSIGNED_INDICATOR_CONFIG_ID
    reading_note: str | None = None
    caveat_note: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
