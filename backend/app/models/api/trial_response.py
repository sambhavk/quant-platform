"""One trial as the search detail endpoint returns it (S-8.8).

`objective_values` is returned in full rather than summarized, because the
standard error that decides the band is only auditable from the individual
scores.
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.api.trial_view import TrialView


class TrialResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    hyperparameters: dict[str, float]
    objective_values: list[float | None]
    objective_mean: float | None
    objective_standard_error: float | None
    is_within_band: bool
    is_recommended: bool
    rank: int | None
    fit_seconds: Decimal
    epochs_used: int | None = None

    @classmethod
    def from_view(cls, view: TrialView) -> TrialResponse:
        trial = view.result
        return cls(
            id=view.id,
            hyperparameters={name: float(value) for name, value in trial.hyperparameters.items()},
            objective_values=list(trial.objective_values),
            objective_mean=trial.objective_mean,
            objective_standard_error=trial.objective_standard_error,
            is_within_band=trial.is_within_band,
            is_recommended=trial.is_recommended,
            rank=trial.rank,
            fit_seconds=view.fit_seconds,
            epochs_used=view.epochs_used,
        )
