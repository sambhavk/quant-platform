"""The active artifact of a strategy version as the API returns it (S-8.5)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.api.trained_model_record import TrainedModelRecord


class TrainedModelResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    strategy_version_id: int
    learner_key: str
    artifact_sha256: str
    artifact_format_version: int
    feature_columns: list[str]
    trained_rows: int
    selection_mode: str
    fitted_on: str
    hyperparameters: dict[str, Any]
    training_seconds: Decimal
    buy_threshold: float | None = None
    sell_threshold: float | None = None
    search_run_id: int | None = None
    selected_trial_id: int | None = None
    created_at: datetime | None = None

    @classmethod
    def from_record(cls, record: TrainedModelRecord) -> TrainedModelResponse:
        return cls(
            id=record.id,
            strategy_version_id=record.strategy_version_id,
            learner_key=record.learner_key,
            artifact_sha256=record.artifact_sha256,
            artifact_format_version=record.artifact_format_version,
            feature_columns=list(record.feature_columns),
            trained_rows=record.trained_rows,
            selection_mode=record.selection_mode,
            fitted_on=record.fitted_on,
            hyperparameters=record.hyperparameters,
            training_seconds=record.training_seconds,
            buy_threshold=record.buy_threshold,
            sell_threshold=record.sell_threshold,
            search_run_id=record.search_run_id,
            selected_trial_id=record.selected_trial_id,
            created_at=record.created_at,
        )
