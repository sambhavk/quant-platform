"""One hyperparameter search run as the list endpoint returns it (S-8.8).

The recommended trial's score travels with the summary, because the list is
read to compare one search against another: a row that names a recommendation
without its score sends the reader into the detail of every run to find out
which search actually found anything.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.api.search_run_record import SearchRunRecord


class SearchRunSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    strategy_version_id: int
    learner_key: str
    search_key: str
    objective_key: str
    candidate_count: int
    abandoned_early: bool
    recommended_trial_id: int | None = None
    recommended_objective_mean: float | None = None
    created_at: datetime | None = None

    @classmethod
    def from_record(cls, record: SearchRunRecord) -> SearchRunSummaryResponse:
        return cls(
            id=record.id or 0,
            strategy_version_id=record.strategy_version_id,
            learner_key=record.learner_key,
            search_key=record.search_key,
            objective_key=record.objective_key,
            candidate_count=record.candidate_count,
            abandoned_early=record.abandoned_early,
            recommended_trial_id=record.recommended_trial_id,
            recommended_objective_mean=(
                None if record.recommended is None else record.recommended.objective_mean
            ),
            created_at=record.created_at,
        )
