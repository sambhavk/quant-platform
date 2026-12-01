"""The backtest job (S-6.18, S-6.16)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.constants.jobs import JOB_TYPE_BACKTEST
from app.models.api.backtest_request import BacktestRequest
from app.services.backtest_orchestrator import BacktestOrchestrator
from app.services.job_handler import JobHandler
from app.services.progress_reporter import ProgressReporter


class BacktestJobHandler(JobHandler):
    def __init__(self, orchestrator: BacktestOrchestrator) -> None:
        self._orchestrator = orchestrator

    @property
    def job_type(self) -> str:
        return JOB_TYPE_BACKTEST

    @property
    def payload_model(self) -> type[BaseModel]:
        return BacktestRequest

    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
        del job_id
        result = self._orchestrator.run(BacktestRequest.model_validate(payload), progress)
        return {
            "run_group_id": str(result.run_group_id),
            "run_ids": list(result.run_ids),
            "periods": list(result.periods),
        }
