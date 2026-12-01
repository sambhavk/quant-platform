"""What POST /api/strategies/{id}/versions/{version_id}/fit accepts (S-8.5).

The version is the path's, not the body's, so this is the ModelFitRequest of
S-6.24 without `strategy_version_id`: a body that could name a different
version than the path would be ambiguous about what is being fitted.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.constants.search import FITTED_ON_TRAINING_AND_VALIDATION
from app.models.api.fitted_on_value import FittedOnValue
from app.models.api.parameter_choice import ParameterChoice

TEST_WINDOW_REQUIRED_MESSAGE = (
    "A fit that runs the test period afterwards needs test_start and test_end."
)
TEST_WINDOW_NOT_APPLICABLE_MESSAGE = (
    "A fit that runs no test period afterwards takes no test window."
)


class VersionFitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search_run_id: int | None = None
    trial_id: int | None = None
    hyperparameters: dict[str, ParameterChoice] | None = None
    fitted_on: FittedOnValue = FITTED_ON_TRAINING_AND_VALIDATION
    run_test_period_after: bool = True
    test_start: date | None = None
    test_end: date | None = None
    idempotency_key: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def require_a_test_window_when_one_will_be_run(self) -> VersionFitRequest:
        """The gate's one button is "Confirm, refit and run the test period",
        so the window that run covers has to arrive with the confirmation: the
        test period belongs to the run and not to the version, and the fit job
        has nowhere else to read it from (S-25.2 G-4, G-5)."""
        has_window = self.test_start is not None and self.test_end is not None
        if self.run_test_period_after and not has_window:
            raise ValueError(TEST_WINDOW_REQUIRED_MESSAGE)
        if not self.run_test_period_after and (
            self.test_start is not None or self.test_end is not None
        ):
            raise ValueError(TEST_WINDOW_NOT_APPLICABLE_MESSAGE)
        return self
