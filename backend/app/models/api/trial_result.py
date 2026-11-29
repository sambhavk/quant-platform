"""One candidate's measured result inside a hyperparameter search (S-6.22).

`objective_mean`, `objective_standard_error` and `rank` are nullable because a
candidate whose every repeat raised is still recorded: the run keeps the row so
the user sees which combination failed, and the aggregation excludes it from
ranking and from the band rather than dropping it (AC-hps-4).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TrialResult:
    hyperparameters: dict[str, int | float]
    objective_values: tuple[float, ...]
    objective_mean: float | None = None
    objective_standard_error: float | None = None
    is_within_band: bool = False
    is_recommended: bool = False
    rank: int | None = None
