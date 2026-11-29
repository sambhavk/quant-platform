"""A constant share count per position: the ML4T POSITION_SIZE behaviour,
kept so ML4T results reproduce exactly (S-6.11, AC-sim-5)."""

from __future__ import annotations

from decimal import Decimal

from app.constants.simulation import (
    DEFAULT_FIXED_SHARES,
    MAXIMUM_SIZER_SHARES,
    MINIMUM_SIZER_SHARES,
    PARAMETER_SHARES,
    PARAMETER_SHARES_LABEL,
    POSITION_SIZER_KEY_FIXED_SHARES,
)
from app.domain.indicators.parameter_spec import KIND_INT, ParameterSpec
from app.domain.simulation.position_sizer import PositionSizer

SHARES_PARAMETER = ParameterSpec(
    name=PARAMETER_SHARES,
    label=PARAMETER_SHARES_LABEL,
    kind=KIND_INT,
    default=DEFAULT_FIXED_SHARES,
    minimum=MINIMUM_SIZER_SHARES,
    maximum=MAXIMUM_SIZER_SHARES,
)


class FixedShareSizer(PositionSizer):
    def __init__(self, shares: int) -> None:
        self._shares = shares

    @property
    def key(self) -> str:
        return POSITION_SIZER_KEY_FIXED_SHARES

    @property
    def parameters(self) -> tuple[ParameterSpec, ...]:
        return (SHARES_PARAMETER,)

    def shares_for_position(
        self,
        position: int,
        price: float,  # noqa: ARG002
        capital: Decimal,  # noqa: ARG002
    ) -> int:
        """Neither the price nor the capital enters a fixed share count; both
        stay in the signature because the sizer is selected at runtime and the
        trade builder calls every member the same way."""
        return self._shares * position
