"""The number a purge gap has to cover, read off a version's label config.

Every case here is about erring long: a horizon reported shorter than the
label really reaches would let an under-sized purge through, which is the
leakage the purge exists to prevent.
"""

from __future__ import annotations

import pytest

from app.constants.learners import DEFAULT_FORWARD_DAYS
from app.constants.simulation import EXECUTION_DELAY_DAYS
from app.domain.labeling.label_horizon import PARAMETER_NAME_FORWARD_DAYS, LabelHorizon
from app.models.api.parameter_choice import ParameterChoice

LONG_FORWARD_DAYS = 20
FRACTIONAL_FORWARD_DAYS = 10.5
ROUNDED_UP_FORWARD_DAYS = 11
UNRELATED_PARAMETER = "buy_quantile"
UNRELATED_VALUE = 0.8


def _choices(**values: int | float | str) -> dict[str, ParameterChoice]:
    return {name: ParameterChoice(value=value) for name, value in values.items()}


def test_the_horizon_is_the_forward_return_plus_the_execution_delay() -> None:
    horizon = LabelHorizon(forward_days=LONG_FORWARD_DAYS)

    assert horizon.trading_days == LONG_FORWARD_DAYS + EXECUTION_DELAY_DAYS


def test_a_versions_own_forward_days_is_what_counts() -> None:
    horizon = LabelHorizon.from_label_parameter_choices(
        _choices(**{PARAMETER_NAME_FORWARD_DAYS: LONG_FORWARD_DAYS})
    )

    assert horizon.forward_days == LONG_FORWARD_DAYS
    assert horizon.trading_days == LONG_FORWARD_DAYS + EXECUTION_DELAY_DAYS


@pytest.mark.parametrize(
    "parameter_choices",
    [{}, _choices(**{UNRELATED_PARAMETER: UNRELATED_VALUE})],
    ids=["no choices at all", "a label that declares no forward return"],
)
def test_an_absent_choice_falls_back_to_the_shipped_default(
    parameter_choices: dict[str, ParameterChoice],
) -> None:
    """Assuming zero would let a purge of zero through, so the conservative
    reading is the shipped forward return."""
    horizon = LabelHorizon.from_label_parameter_choices(parameter_choices)

    assert horizon == LabelHorizon.shipped_default()
    assert horizon.forward_days == DEFAULT_FORWARD_DAYS


def test_a_fractional_choice_rounds_up_so_the_purge_is_never_short() -> None:
    horizon = LabelHorizon.from_label_parameter_choices(
        _choices(**{PARAMETER_NAME_FORWARD_DAYS: FRACTIONAL_FORWARD_DAYS})
    )

    assert horizon.forward_days == ROUNDED_UP_FORWARD_DAYS
