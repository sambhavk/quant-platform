"""The hyperparameter search tables (S-6.22, S-7.12)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.search_run_record import SearchRunRecord
from app.models.api.trial_result import TrialResult
from app.models.api.trial_view import TrialView


class SearchRunRepository(ABC):
    @abstractmethod
    def save(self, record: SearchRunRecord) -> SearchRunRecord:
        """Inserts the run with a null recommended trial, inserts every trial,
        then points the run at the recommended one - all inside one
        transaction, which is how the circular foreign key of S-7.12 is
        resolved. Returns the record with its identifiers filled in."""

    @abstractmethod
    def get(self, search_run_id: int) -> SearchRunRecord: ...

    @abstractmethod
    def list_for_version(self, strategy_version_id: int) -> tuple[SearchRunRecord, ...]: ...

    @abstractmethod
    def list_search_runs(
        self, limit: int, offset: int, strategy_version_id: int | None = None
    ) -> tuple[SearchRunRecord, ...]:
        """Newest first, with their trials."""

    @abstractmethod
    def count_search_runs(self, strategy_version_id: int | None = None) -> int: ...

    @abstractmethod
    def list_trial_views(self, search_run_id: int) -> tuple[TrialView, ...]:
        """Every trial of the run with its identity and timing, ranked first
        and nulls last, which is what the trial table shows (S-8.8)."""

    @abstractmethod
    def get_trial(self, trial_id: int) -> tuple[int, TrialResult]:
        """Returns the trial's own search run id alongside it, so the fit
        service can check that the trial belongs to the search it was told."""
