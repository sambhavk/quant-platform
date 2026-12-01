"""One row of the indicator registry list (S-25.2 G-1)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.domain.indicators.indicator_definition import IndicatorDefinition
from app.models.api.indicator_config_response import IndicatorConfigResponse


class IndicatorRegistryEntryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    indicator_key: str
    label: str
    description: str
    input_columns: list[str]
    output_name: str
    active_config: IndicatorConfigResponse
    version_count: int
    pinned_by_count: int
    changed_at: datetime | None = None

    @classmethod
    def from_definition(
        cls,
        definition: IndicatorDefinition,
        active_config: IndicatorConfigResponse,
        version_count: int,
        pinned_by_count: int,
    ) -> IndicatorRegistryEntryResponse:
        return cls(
            indicator_key=definition.key,
            label=definition.label,
            description=definition.description,
            input_columns=list(definition.input_columns),
            output_name=definition.output_name,
            active_config=active_config,
            version_count=version_count,
            pinned_by_count=pinned_by_count,
            changed_at=active_config.created_at,
        )
