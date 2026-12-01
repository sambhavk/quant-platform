"""The model-fit job's payload (S-6.18)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.constants.search import FITTED_ON_TRAINING_AND_VALIDATION


class ModelFitPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy_version_id: int
    search_run_id: int | None = None
    trial_id: int | None = None
    hyperparameters: dict[str, float | int | str] | None = None
    fitted_on: str = FITTED_ON_TRAINING_AND_VALIDATION
    # The test-period run the gate's single button asks for, with the window
    # it covers. Carried on the payload rather than enqueued by the router,
    # because the run may only happen if the fit succeeded (S-25.2 G-5).
    run_test_period_after: bool = False
    test_start: date | None = None
    test_end: date | None = None
    seed: int | None = None
