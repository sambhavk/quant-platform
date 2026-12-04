"""Spend a fixed fraction of capital on each position, rounded down to a whole
round lot."""

from __future__ import annotations

from decimal import Decimal

from app.constants.simulation import (
    DEFAULT_CAPITAL_FRACTION,
    DEFAULT_ROUND_LOT,
    MAXIMUM_CAPITAL_FRACTION,
    MAXIMUM_ROUND_LOT,
    MINIMUM_CAPITAL_FRACTION,
    MINIMUM_ROUND_LOT,
    PARAMETER_CAPITAL_FRACTION,
    PARAMETER_CAPITAL_FRACTION_LABEL,
    PARAMETER_ROUND_LOT,
    PARAMETER_ROUND_LOT_LABEL,
    POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION,
)
from app.domain.indicators.parameter_spec import KIND_FLOAT, KIND_INT, ParameterSpec
from app.domain.simulation.money import to_money
from app.domain.simulation.position_sizer import PositionSizer

CAPITAL_FRACTION_PARAMETER = ParameterSpec(
    name=PARAMETER_CAPITAL_FRACTION,
    label=PARAMETER_CAPITAL_FRACTION_LABEL,
    kind=KIND_FLOAT,
    default=float(DEFAULT_CAPITAL_FRACTION),
    minimum=MINIMUM_CAPITAL_FRACTION,
    maximum=MAXIMUM_CAPITAL_FRACTION,
)
ROUND_LOT_PARAMETER = ParameterSpec(
    name=PARAMETER_ROUND_LOT,
    label=PARAMETER_ROUND_LOT_LABEL,
    kind=KIND_INT,
    default=DEFAULT_ROUND_LOT,
    minimum=MINIMUM_ROUND_LOT,
    maximum=MAXIMUM_ROUND_LOT,
)


class FixedCapitalFractionSizer(PositionSizer):
    def __init__(
        self, capital_fraction: Decimal | float, round_lot: int = DEFAULT_ROUND_LOT
    ) -> None:
        # The fraction arrives either from a constant, as a Decimal, or from a
        # catalog parameter, where its declared kind is float. It is coerced
        # once here rather than at every multiplication, because mixing
        # Decimal money with a float is a TypeError in Python and silently
        # inexact everywhere else.
        self._capital_fraction = to_money(capital_fraction)
        self._round_lot = round_lot

    @property
    def key(self) -> str:
        return POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION

    @property
    def parameters(self) -> tuple[ParameterSpec, ...]:
        return CAPITAL_FRACTION_PARAMETER, ROUND_LOT_PARAMETER

    @property
    def round_lot(self) -> int:
        return self._round_lot

    def shares_for_position(self, position: int, price: float, capital: Decimal) -> int:
        affordable = int((capital * self._capital_fraction) / to_money(price))
        return affordable // self._round_lot * self._round_lot * position
