"""The confirmed-fit job (S-6.18, S-6.24)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.constants.jobs import (
    FOLLOW_ON_IDEMPOTENCY_KEY,
    JOB_RESULT_BACKTEST_JOB_ID,
    JOB_RESULT_TRAINED_MODEL_ID,
    JOB_TYPE_BACKTEST,
    JOB_TYPE_MODEL_FIT,
    PAYLOAD_DUMP_MODE,
)
from app.constants.market import PERIOD_TEST
from app.constants.simulation import PARAMETER_CAPITAL_FRACTION
from app.models.api.backtest_request import BacktestRequest
from app.models.api.model_fit_payload import ModelFitPayload
from app.models.api.model_fit_request import ModelFitRequest
from app.models.api.parameter_choice import ParameterChoice
from app.repositories.job_repository import JobRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.services.job_handler import JobHandler
from app.services.model_fit_service import ModelFitService
from app.services.progress_reporter import ProgressReporter


class ModelFitJobHandler(JobHandler):
    def __init__(
        self,
        fit_service: ModelFitService,
        strategy_read_repository: StrategyReadRepository,
        job_repository: JobRepository,
        default_starting_capital: Decimal,
        default_cost_model_key: str,
        default_capital_fraction: Decimal,
    ) -> None:
        self._fit_service = fit_service
        self._strategy_read_repository = strategy_read_repository
        self._job_repository = job_repository
        self._default_starting_capital = default_starting_capital
        self._default_cost_model_key = default_cost_model_key
        self._default_capital_fraction = default_capital_fraction

    @property
    def job_type(self) -> str:
        return JOB_TYPE_MODEL_FIT

    @property
    def payload_model(self) -> type[BaseModel]:
        return ModelFitPayload

    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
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
                fitted_on=request.fitted_on,
            ),
            progress,
            seed,
        )
        return {
            JOB_RESULT_TRAINED_MODEL_ID: record.id,
            "learner_key": record.learner_key,
            "selection_mode": record.selection_mode,
            "fitted_on": record.fitted_on,
            "trained_rows": record.trained_rows,
            "hyperparameters": record.hyperparameters,
            # The gate's single button is "Confirm, refit and run the test
            # period", so the run is enqueued here, after the artifact exists:
            # a fit that failed must not leave a backtest queued against a
            # model that was never written (S-25.2 G-5).
            JOB_RESULT_BACKTEST_JOB_ID: self._enqueue_test_period(request, seed, job_id),
        }

    def _enqueue_test_period(self, request: ModelFitPayload, seed: int, job_id: int) -> int | None:
        """None when the confirmation asked for no run. The run's capital and
        cost model come from the platform defaults, because the gate asks for
        one thing - the test period of the model just fitted - and offers no
        form for the rest; a run that needs different settings is submitted
        through POST /api/runs."""
        if not request.run_test_period_after:
            return None
        backtest = BacktestRequest(
            strategy_version_id=request.strategy_version_id,
            periods=[PERIOD_TEST],
            start_date=request.test_start,
            end_date=request.test_end,
            starting_capital=self._default_starting_capital,
            cost_model_key=self._default_cost_model_key,
            # The configured fraction, not the sizer's own default of the whole
            # account: a position that spends every rupee cannot also pay the
            # costs of buying it, so the first order would be refused.
            position_sizer_parameters={
                PARAMETER_CAPITAL_FRACTION: ParameterChoice(
                    value=float(self._default_capital_fraction)
                )
            },
            seed=seed,
        )
        record = self._job_repository.enqueue(
            JOB_TYPE_BACKTEST,
            backtest.model_dump(mode=PAYLOAD_DUMP_MODE),
            # Keyed on this fit job, so a retry after a crashed worker finds
            # the run it already queued instead of queueing a second one: the
            # queue's idempotency key is the only thing that can tell the
            # retry apart from a fresh confirmation.
            FOLLOW_ON_IDEMPOTENCY_KEY.format(job_id=job_id),
        )
        return record.id

    @staticmethod
    def _as_choices(
        hyperparameters: dict[str, float | int | str] | None,
    ) -> dict[str, ParameterChoice] | None:
        """A stored payload holds plain values; the fit service validates them
        as parameter choices so an override obeys the declared bounds."""
        if hyperparameters is None:
            return None
        return {name: ParameterChoice(value=value) for name, value in hyperparameters.items()}
