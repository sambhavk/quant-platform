"""One strategy version's pin on an indicator, as the detail screen's
Strategies tab reads it (S-25.2 G-1)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.api.indicator_config_usage import IndicatorConfigUsage


class IndicatorUsageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy_id: int
    strategy_name: str
    strategy_kind: str
    strategy_version_id: int
    strategy_version_number: int
    indicator_config_id: int
    indicator_config_version_number: int
    parameters: dict[str, Any]
    column_name: str
    is_behind_active: bool

    @classmethod
    def from_usage(
        cls, usage: IndicatorConfigUsage, active_config_id: int
    ) -> IndicatorUsageResponse:
        return cls(
            strategy_id=usage.strategy_id,
            strategy_name=usage.strategy_name,
            strategy_kind=usage.strategy_kind,
            strategy_version_id=usage.strategy_version_id,
            strategy_version_number=usage.strategy_version_number,
            indicator_config_id=usage.indicator_config_id,
            indicator_config_version_number=usage.indicator_config_version_number,
            parameters=usage.parameters,
            column_name=usage.column_name,
            is_behind_active=usage.indicator_config_id != active_config_id,
        )
