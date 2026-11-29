"""The single call site that populates PositionSizerRegistry. A volatility-
target sizer is one import and one register call here (S-24.14)."""

from __future__ import annotations

from app.constants.simulation import (
    POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION,
    POSITION_SIZER_KEY_FIXED_SHARES,
    POSITION_SIZER_LABEL_FIXED_CAPITAL_FRACTION,
    POSITION_SIZER_LABEL_FIXED_SHARES,
)
from app.domain.simulation.fixed_capital_fraction_sizer import (
    CAPITAL_FRACTION_PARAMETER,
    ROUND_LOT_PARAMETER,
    FixedCapitalFractionSizer,
)
from app.domain.simulation.fixed_share_sizer import SHARES_PARAMETER, FixedShareSizer
from app.domain.simulation.position_sizer_definition import PositionSizerDefinition
from app.domain.simulation.position_sizer_registry import PositionSizerRegistry


def register_builtin_position_sizers(registry: PositionSizerRegistry) -> None:
    registry.register(
        PositionSizerDefinition(
            key=POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION,
            label=POSITION_SIZER_LABEL_FIXED_CAPITAL_FRACTION,
            factory=FixedCapitalFractionSizer,
            parameters=(CAPITAL_FRACTION_PARAMETER, ROUND_LOT_PARAMETER),
        )
    )
    registry.register(
        PositionSizerDefinition(
            key=POSITION_SIZER_KEY_FIXED_SHARES,
            label=POSITION_SIZER_LABEL_FIXED_SHARES,
            factory=FixedShareSizer,
            parameters=(SHARES_PARAMETER,),
        )
    )
