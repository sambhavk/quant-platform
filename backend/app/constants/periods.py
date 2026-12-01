"""The split presets the Periods tab offers (S-25.2 G-4).

Fractions rather than session counts, because the same preset has to apply to
any window length, and a constant table rather than a registry because a
preset carries no behaviour - only three numbers that the planner turns into
dates (S-24.0 draws that line).

The percents are of the sessions that remain once both purge gaps are taken
out of the window, so 60/20/20 divides the data a model can actually be fitted
and measured on. The test period absorbs the rounding, being the one period
whose exact length nobody declared.
"""

from __future__ import annotations

from typing import Final

SPLIT_KEY_60_20_20: Final = "60_20_20"
SPLIT_KEY_70_15_15: Final = "70_15_15"
SPLIT_KEY_CUSTOM: Final = "custom"

# Integer percents rather than float fractions, and the planner divides rather
# than multiplying: 0.7 * 90 is 62.99999999999999 in binary floating point, so
# a floored fraction hands the training period 62 sessions where the preset
# promises 63, and the test period silently absorbs the lost session.
PERCENT_DENOMINATOR: Final = 100
TRAINING_PERCENTS: Final[dict[str, int]] = {
    SPLIT_KEY_60_20_20: 60,
    SPLIT_KEY_70_15_15: 70,
}
VALIDATION_PERCENTS: Final[dict[str, int]] = {
    SPLIT_KEY_60_20_20: 20,
    SPLIT_KEY_70_15_15: 15,
}
SPLIT_KEYS: Final[tuple[str, ...]] = (
    SPLIT_KEY_60_20_20,
    SPLIT_KEY_70_15_15,
    SPLIT_KEY_CUSTOM,
)
DEFAULT_SPLIT_KEY: Final = SPLIT_KEY_60_20_20
