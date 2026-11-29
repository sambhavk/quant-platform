"""One search run with every trial it attempted (S-8.8).

A trial whose every repeat raised is returned with null mean, standard error
and rank, so the client shows it as attempted-and-failed rather than dropping
it.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from app.models.api.search_run_record import SearchRunRecord
from app.models.api.search_run_summary_response import SearchRunSummaryResponse
from app.models.api.trial_response import TrialResponse
from app.models.api.trial_view import TrialView


class SearchRunDetailResponse(SearchRunSummaryResponse):
    training_start: date
    training_end: date
    validation_start: date
    validation_end: date
    repeat_count: int
    standard_error_multiple: float
    seed: int
    trials: list[TrialResponse] = []

    @classmethod
    def from_record(
        cls, record: SearchRunRecord, trials: Sequence[TrialView] = ()
    ) -> SearchRunDetailResponse:
        summary = SearchRunSummaryResponse.from_record(record)
        return cls(
            **summary.model_dump(),
            training_start=record.training_start,
            training_end=record.training_end,
            validation_start=record.validation_start,
            validation_end=record.validation_end,
            repeat_count=record.repeat_count,
            standard_error_multiple=record.standard_error_multiple,
            seed=record.seed,
            trials=[TrialResponse.from_view(view) for view in trials],
        )
