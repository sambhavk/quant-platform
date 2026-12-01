"""The hyperparameter-search job (S-6.18, D-15).

The search and the fit are separate job types because a human decision sits
between them: this job stops at a recommendation and writes no artifact.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.constants.jobs import JOB_TYPE_HYPERPARAMETER_SEARCH
from app.constants.search import DEFAULT_SEARCH_OBJECTIVE
from app.models.api.hyperparameter_search_payload import HyperparameterSearchPayload
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.services.hyperparameter_search_service import HyperparameterSearchService
from app.services.job_handler import JobHandler
from app.services.progress_reporter import ProgressReporter

SearchServiceFactory = Callable[[str], HyperparameterSearchService]


class HyperparameterSearchJobHandler(JobHandler):
    def __init__(
        self,
        search_service_factory: SearchServiceFactory,
        strategy_read_repository: StrategyReadRepository,
    ) -> None:
        self._search_service_factory = search_service_factory
        self._strategy_read_repository = strategy_read_repository

    @property
    def job_type(self) -> str:
        return JOB_TYPE_HYPERPARAMETER_SEARCH

    @property
    def payload_model(self) -> type[BaseModel]:
        return HyperparameterSearchPayload

    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
        del job_id
        request = HyperparameterSearchPayload.model_validate(payload)
        service = self._search_service_factory(request.objective_key or DEFAULT_SEARCH_OBJECTIVE)
        seed = (
            request.seed
            if request.seed is not None
            else self._version_seed(request.strategy_version_id)
        )
        record = service.run(request.strategy_version_id, progress, seed, request.search_key)
        return {
            "search_run_id": record.id,
            "learner_key": record.learner_key,
            "search_key": record.search_key,
            "objective_key": record.objective_key,
            "candidate_count": record.candidate_count,
            "abandoned_early": record.abandoned_early,
            "recommended_trial_id": record.recommended_trial_id,
        }

    def _version_seed(self, strategy_version_id: int) -> int:
        """The version's own seed, so a search is reproducible without the
        caller having to remember one (R-16)."""
        return self._strategy_read_repository.get_version_view(strategy_version_id).seed
