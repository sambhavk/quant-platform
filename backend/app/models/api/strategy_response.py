"""One strategy as the list and create endpoints return it (S-8.5)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_response import StrategyVersionResponse

NEWEST_VERSION_INDEX = 0


class StrategyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    name: str
    kind: str
    symbol_id: int
    description: str | None = None
    symbol: str | None = None
    exchange_key: str | None = None
    current_version_id: int | None = None
    archived_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    current_version: StrategyVersionResponse | None = None

    @classmethod
    def from_summary(cls, summary: StrategySummary) -> StrategyResponse:
        return cls(**cls.shared_fields(summary))

    @classmethod
    def shared_fields(cls, summary: StrategySummary) -> dict[str, Any]:
        """The projection both this model and the detail model build on, so
        the two can never drift apart."""
        newest = summary.versions[NEWEST_VERSION_INDEX] if summary.versions else None
        return {
            "id": summary.id or 0,
            "name": summary.name,
            "kind": summary.kind,
            "symbol_id": summary.symbol_id,
            "description": summary.description,
            "symbol": summary.symbol,
            "exchange_key": summary.exchange_key,
            "current_version_id": summary.current_version_id,
            "archived_at": summary.archived_at,
            "created_at": summary.created_at,
            "updated_at": summary.updated_at,
            "current_version": (
                StrategyVersionResponse.from_summary(newest) if newest is not None else None
            ),
        }
