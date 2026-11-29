"""A persisted model artifact's row, as the services and the API see it
(S-6.17, S-6.24)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass(frozen=True, slots=True)
class TrainedModelRecord:
    id: int
    strategy_version_id: int
    learner_key: str
    artifact_path: str
    artifact_sha256: str
    artifact_format_version: int
    feature_columns: tuple[str, ...]
    trained_rows: int
    selection_mode: str
    fitted_on: str
    hyperparameters: dict[str, Any]
    training_seconds: Decimal
    buy_threshold: float | None = None
    sell_threshold: float | None = None
    search_run_id: int | None = None
    selected_trial_id: int | None = None
    job_id: int | None = None
    created_at: datetime | None = None
    superseded_at: datetime | None = None
    extra: dict[str, Any] = field(default_factory=dict)
