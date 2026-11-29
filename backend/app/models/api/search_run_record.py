"""One executed hyperparameter search (S-6.22, S-7.12).

The training and validation dates are snapshotted onto the record, so a later
edit of the version cannot rewrite what a search measured, and the band width
is snapshotted so changing the constant never moves an old band.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from app.models.api.trial_result import TrialResult


@dataclass(frozen=True, slots=True)
class SearchRunRecord:
    strategy_version_id: int
    learner_key: str
    search_key: str
    objective_key: str
    training_start: date
    training_end: date
    validation_start: date
    validation_end: date
    repeat_count: int
    candidate_count: int
    abandoned_early: bool
    standard_error_multiple: float
    seed: int
    trials: tuple[TrialResult, ...]
    id: int | None = None
    job_id: int | None = None
    recommended_trial_id: int | None = None
    created_at: datetime | None = None

    @property
    def recommended(self) -> TrialResult | None:
        return next((trial for trial in self.trials if trial.is_recommended), None)
