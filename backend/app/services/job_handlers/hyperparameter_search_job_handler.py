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

# The objective and the short policy are both per-run facts the service cannot
# choose for itself: the objective is the caller's, and the short policy is the
# version's, and the scoring simulator has to be built around both.
SearchServiceFactory = Callable[[str, bool], HyperparameterSearchService]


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
        # One read of the version, which decides two things about the search:
        # the seed it replays with, and whether its trials may be simulated
        # short. A trial scored by a simulator that refuses the positions the
        # strategy is configured to take has no score at all (S-6.22).
        view = self._strategy_read_repository.get_version_view(request.strategy_version_id)
        service = self._search_service_factory(
            request.objective_key or DEFAULT_SEARCH_OBJECTIVE, view.allow_short
        )
        seed = request.seed if request.seed is not None else view.seed
        record = service.run(
            request.strategy_version_id,
            progress,
            seed,
            request.search_key,
            request.candidate_grid,
        )
        return {
            "search_run_id": record.id,
            "learner_key": record.learner_key,
            "search_key": record.search_key,
            "objective_key": record.objective_key,
            "candidate_count": record.candidate_count,
            "abandoned_early": record.abandoned_early,
            "recommended_trial_id": record.recommended_trial_id,
        }
