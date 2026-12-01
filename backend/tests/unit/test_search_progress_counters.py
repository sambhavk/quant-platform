"""S-25.2 G-5: the counters the Jobs screen prints beside the bar.

A unit case because the arithmetic is the whole point: a grid of fifteen
candidates fitted five times each is seventy-five fits, and the screen reads
"trial 11 / 15 · fit 53 / 75" off these numbers.
"""

from __future__ import annotations

import pytest

from app.constants.jobs import (
    PROGRESS_DETAIL_FITS_DONE,
    PROGRESS_DETAIL_FITS_TOTAL,
    PROGRESS_DETAIL_TRIALS_DONE,
    PROGRESS_DETAIL_TRIALS_TOTAL,
)
from app.services.search_progress_counters import SearchProgressCounters

TRIALS = 15
REPEATS = 5
FITS = TRIALS * REPEATS


@pytest.fixture
def counters() -> SearchProgressCounters:
    return SearchProgressCounters(trials_total=TRIALS, repeat_count=REPEATS)


def test_the_first_fit_of_a_trial_leaves_the_trial_count_behind(
    counters: SearchProgressCounters,
) -> None:
    """A half-fitted candidate has no score, so it is not done: after the
    first of five repeats of the eleventh trial, ten trials are done."""
    fraction, detail = counters.after_fit(trial_index=10, repeat_index=0)

    assert detail[PROGRESS_DETAIL_TRIALS_DONE] == 10
    assert detail[PROGRESS_DETAIL_FITS_DONE] == 51
    assert detail[PROGRESS_DETAIL_TRIALS_TOTAL] == TRIALS
    assert detail[PROGRESS_DETAIL_FITS_TOTAL] == FITS
    assert fraction == pytest.approx(51 / FITS)


def test_the_last_fit_of_a_trial_completes_it(counters: SearchProgressCounters) -> None:
    _fraction, detail = counters.after_fit(trial_index=10, repeat_index=REPEATS - 1)

    assert detail[PROGRESS_DETAIL_TRIALS_DONE] == 11
    assert detail[PROGRESS_DETAIL_FITS_DONE] == 55


def test_the_last_fit_of_the_search_reports_everything_done(
    counters: SearchProgressCounters,
) -> None:
    fraction, detail = counters.after_fit(trial_index=TRIALS - 1, repeat_index=REPEATS - 1)

    assert fraction == 1.0
    assert detail[PROGRESS_DETAIL_TRIALS_DONE] == TRIALS
    assert detail[PROGRESS_DETAIL_FITS_DONE] == FITS


def test_a_single_fit_method_counts_one_fit_per_trial() -> None:
    """The "none" method enumerates one candidate and fits it once, so the
    counters have to hold up at a repeat count of one."""
    single = SearchProgressCounters(trials_total=1, repeat_count=1)

    fraction, detail = single.after_fit(trial_index=0, repeat_index=0)

    assert fraction == 1.0
    assert detail[PROGRESS_DETAIL_TRIALS_DONE] == 1
    assert detail[PROGRESS_DETAIL_FITS_TOTAL] == 1


def test_an_abandoned_search_reports_the_totals_it_really_ran(
    counters: SearchProgressCounters,
) -> None:
    """A method that stops after three of fifteen candidates must not leave a
    full bar beside "trial 3 / 15": the final report is of the search as it
    turned out."""
    abandoned = counters.abandoned_at(trials_run=3)

    fraction, detail = abandoned.after_fit(trial_index=2, repeat_index=REPEATS - 1)

    assert fraction == 1.0
    assert detail[PROGRESS_DETAIL_TRIALS_DONE] == 3
    assert detail[PROGRESS_DETAIL_TRIALS_TOTAL] == 3
    assert detail[PROGRESS_DETAIL_FITS_TOTAL] == 3 * REPEATS
