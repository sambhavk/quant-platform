"""One strategy version as the API returns it (S-8.5)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.api.strategy_version_summary import StrategyVersionSummary


class StrategyVersionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    strategy_id: int
    version_number: int
    config: dict[str, Any]
    resolved_parameters: dict[str, Any]
    seed: int
    allow_short: bool
    config_schema_version: int
    training_start: date | None = None
    training_end: date | None = None
    validation_start: date | None = None
    validation_end: date | None = None
    created_at: datetime | None = None

    @classmethod
    def from_summary(cls, summary: StrategyVersionSummary) -> StrategyVersionResponse:
        return cls(
            id=summary.id or 0,
            strategy_id=summary.strategy_id or 0,
            version_number=summary.version_number or 0,
            config=summary.config,
            resolved_parameters=summary.resolved_parameters,
            seed=summary.seed,
            allow_short=summary.allow_short,
            config_schema_version=summary.config_schema_version,
            training_start=summary.training_start,
            training_end=summary.training_end,
            validation_start=summary.validation_start,
            validation_end=summary.validation_end,
            created_at=summary.created_at,
        )
