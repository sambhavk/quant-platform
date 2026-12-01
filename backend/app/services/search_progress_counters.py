"""The counters a hyperparameter search reports while it runs (S-25.2 G-5).

A small object rather than four locals threaded through two methods: the
fraction and the counters have to describe the same moment, and the arithmetic
that keeps them in step - fits per trial, trials done from fits done - belongs
in one place that a unit test can state outright.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.constants.jobs import (
    PROGRESS_DETAIL_FITS_DONE,
    PROGRESS_DETAIL_FITS_TOTAL,
    PROGRESS_DETAIL_TRIALS_DONE,
    PROGRESS_DETAIL_TRIALS_TOTAL,
)

FIRST_INDEX_OFFSET = 1


@dataclass(frozen=True, slots=True)
class SearchProgressCounters:
    trials_total: int
    repeat_count: int

    @property
    def fits_total(self) -> int:
        return self.trials_total * self.repeat_count

    def abandoned_at(self, trials_run: int) -> SearchProgressCounters:
        """The same search, as it turned out: a method that abandons early
        never reaches the candidates it planned, so the totals it reports at
        the end have to be the ones it actually ran. Without this the screen
        shows a full bar beside "trial 3 / 15"."""
        return SearchProgressCounters(trials_total=trials_run, repeat_count=self.repeat_count)

    def after_fit(self, trial_index: int, repeat_index: int) -> tuple[float, dict[str, Any]]:
        """The fraction and the detail after that fit finished.

        `trials_done` counts whole trials, so it only moves on the last repeat
        of a trial: a half-fitted candidate has no score and is not done. The
        fraction is fits rather than trials, because that is the finer of the
        two and the one the screen's bar follows.
        """
        fits_done = trial_index * self.repeat_count + repeat_index + FIRST_INDEX_OFFSET
        return fits_done / self.fits_total, {
            PROGRESS_DETAIL_TRIALS_DONE: fits_done // self.repeat_count,
            PROGRESS_DETAIL_TRIALS_TOTAL: self.trials_total,
            PROGRESS_DETAIL_FITS_DONE: fits_done,
            PROGRESS_DETAIL_FITS_TOTAL: self.fits_total,
        }
