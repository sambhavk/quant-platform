"""How many sessions a preset gives the training and validation periods
(S-25.2 G-4).

A function of its own, and not three lines inside the planner, because this is
where a floating-point preset goes wrong and the only place a test can say so
directly: a split whose periods must each hold at least
MINIMUM_PERIOD_TRADING_DAYS sessions cannot be driven through the API at the
window sizes where `0.7 * usable` lands below the integer it should be.

The test period takes whatever is left, so it is not allocated here.
"""

from __future__ import annotations

from app.constants.periods import PERCENT_DENOMINATOR, TRAINING_PERCENTS, VALIDATION_PERCENTS


def allocate_split_sessions(usable_sessions: int, split_key: str) -> tuple[int, int]:
    """The training and validation session counts for that preset.

    Multiplied then divided in integers rather than scaled by a float
    fraction: `0.7 * 90` is 62.99999999999999, so flooring a float hands the
    training period 62 sessions where 70% of 90 is 63, and the test period
    silently absorbs the difference.
    """
    return (
        TRAINING_PERCENTS[split_key] * usable_sessions // PERCENT_DENOMINATOR,
        VALIDATION_PERCENTS[split_key] * usable_sessions // PERCENT_DENOMINATOR,
    )
