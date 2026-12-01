"""One stored indicator configuration as the API returns it (S-25.2 G-1).

`state` and `pinned_by_count` are derived, not stored: the Versions tab needs
both on every row, and deriving them here keeps the one definition of "in use"
next to the delete that enforces it.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.constants.indicators import (
    INDICATOR_CONFIG_STATE_ACTIVE,
    INDICATOR_CONFIG_STATE_IN_USE,
    INDICATOR_CONFIG_STATE_RETIRED,
)
from app.models.api.indicator_config_record import IndicatorConfigRecord

NO_PINS = 0


class IndicatorConfigResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    indicator_key: str
    version_number: int
    parameters: dict[str, Any]
    plot_axis: str
    warmup_bars: int
    is_active: bool
    state: str
    pinned_by_count: int
    reading_note: str | None = None
    caveat_note: str | None = None
    created_at: datetime | None = None

    @classmethod
    def from_record(
        cls, record: IndicatorConfigRecord, pinned_by_count: int
    ) -> IndicatorConfigResponse:
        return cls(
            id=record.id,
            indicator_key=record.indicator_key,
            version_number=record.version_number,
            parameters=record.parameters,
            plot_axis=record.plot_axis,
            warmup_bars=record.warmup_bars,
            is_active=record.is_active,
            state=cls._state(record.is_active, pinned_by_count),
            pinned_by_count=pinned_by_count,
            reading_note=record.reading_note,
            caveat_note=record.caveat_note,
            created_at=record.created_at,
        )

    @staticmethod
    def _state(is_active: bool, pinned_by_count: int) -> str:
        if is_active:
            return INDICATOR_CONFIG_STATE_ACTIVE
        if pinned_by_count > NO_PINS:
            return INDICATOR_CONFIG_STATE_IN_USE
        return INDICATOR_CONFIG_STATE_RETIRED
