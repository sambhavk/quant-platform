"""The confirmed-fit job (S-6.18, S-6.24)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.constants.jobs import JOB_TYPE_MODEL_FIT
from app.models.api.job_payloads import ModelFitPayload
from app.models.api.model_fit_request import ModelFitRequest
from app.models.api.parameter_choice import ParameterChoice
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.services.job_handler import JobHandler
from app.services.model_fit_service import ModelFitService
from app.services.progress_reporter import ProgressReporter


class ModelFitJobHandler(JobHandler):
    def __init__(
        self,
        fit_service: ModelFitService,
        strategy_read_repository: StrategyReadRepository,
    ) -> None:
        self._fit_service = fit_service
        self._strategy_read_repository = strategy_read_repository

    @property
    def job_type(self) -> str:
        return JOB_TYPE_MODEL_FIT

    @property
    def payload_model(self) -> type[BaseModel]:
        return ModelFitPayload

    def execute(self, payload: dict[str, Any], progress: ProgressReporter) -> dict[str, Any]:
        request = ModelFitPayload.model_validate(payload)
        seed = (
            request.seed
            if request.seed is not None
            else self._strategy_read_repository.get_version_view(request.strategy_version_id).seed
        )
        record = self._fit_service.fit_confirmed(
            ModelFitRequest(
                strategy_version_id=request.strategy_version_id,
                search_run_id=request.search_run_id,
                trial_id=request.trial_id,
                hyperparameters=self._as_choices(request.hyperparameters),
            ),
            progress,
            seed,
        )
        return {
            "trained_model_id": record.id,
            "learner_key": record.learner_key,
            "selection_mode": record.selection_mode,
            "fitted_on": record.fitted_on,
            "trained_rows": record.trained_rows,
            "hyperparameters": record.hyperparameters,
        }

    @staticmethod
    def _as_choices(
        hyperparameters: dict[str, float | int | str] | None,
    ) -> dict[str, ParameterChoice] | None:
        """A stored payload holds plain values; the fit service validates them
        as parameter choices so an override obeys the declared bounds."""
        if hyperparameters is None:
            return None
        return {name: ParameterChoice(value=value) for name, value in hyperparameters.items()}
