"""S-25.2 G-4: the preset arithmetic, at window sizes the API cannot reach.

Each period of a split has to hold at least MINIMUM_PERIOD_TRADING_DAYS
sessions, so a 90-session split is refused end to end - which is exactly where
a float preset miscounts. Testing the allocation directly is the only way to
hold that line.
"""

from __future__ import annotations

import math

import pytest

from app.constants.periods import SPLIT_KEY_60_20_20, SPLIT_KEY_70_15_15, SPLIT_KEYS
from app.services.split_allocator import allocate_split_sessions

FLOAT_TRAP_SESSIONS = 90
FLOAT_TRAP_TRAINING = 63
FLOAT_TRAP_VALIDATION = 13
SCANNED_SESSIONS = 5_000
PRESET_FLOAT_FRACTIONS = {SPLIT_KEY_60_20_20: (0.6, 0.2), SPLIT_KEY_70_15_15: (0.7, 0.15)}


def test_seventy_percent_of_ninety_is_sixty_three() -> None:
    """0.7 * 90 is 62.99999999999999 in binary floating point, so a floored
    float fraction would answer 62 and hand the test period a session the
    preset promised to training."""
    training, validation = allocate_split_sessions(FLOAT_TRAP_SESSIONS, SPLIT_KEY_70_15_15)

    assert training == FLOAT_TRAP_TRAINING
    assert validation == FLOAT_TRAP_VALIDATION


@pytest.mark.parametrize("split_key", [key for key in SPLIT_KEYS if key in PRESET_FLOAT_FRACTIONS])
def test_no_window_size_is_short_of_its_exact_percent(split_key: str) -> None:
    """The integer arithmetic never falls below the exact percent, which the
    float version does for 70 window sizes under five thousand."""
    training_fraction, validation_fraction = PRESET_FLOAT_FRACTIONS[split_key]
    for usable_sessions in range(1, SCANNED_SESSIONS):
        training, validation = allocate_split_sessions(usable_sessions, split_key)
        assert training >= math.floor(training_fraction * usable_sessions)
        assert validation >= math.floor(validation_fraction * usable_sessions)
        assert training + validation <= usable_sessions


def test_the_two_periods_never_claim_the_whole_window() -> None:
    """The test period takes the remainder, so it is only ever empty when the
    window itself is: a preset that allocated everything would leave nothing
    to measure on."""
    for usable_sessions in range(2, SCANNED_SESSIONS):
        training, validation = allocate_split_sessions(usable_sessions, SPLIT_KEY_60_20_20)
        assert usable_sessions - training - validation > 0
