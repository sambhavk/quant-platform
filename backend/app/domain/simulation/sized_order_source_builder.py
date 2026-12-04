"""Target positions in, the orders one run will place out, with the execution
delay that makes a backtest honest.

The delay is applied here and nowhere else: a strategy decides on a bar's
close and the order fills on the next bar, so a signal can never pay itself
and bar zero trades nothing, whatever the strategy decided for it.

Only the shift lives here. How many shares a position is worth is decided
during the simulation, because it depends on the equity the account holds when
the order is placed.
"""

from __future__ import annotations

import pandas as pd

from app.constants.simulation import ALLOW_NEGATIVE_CASH_DEFAULT, EXECUTION_DELAY_DAYS
from app.domain.simulation.cost_model import CostModel
from app.domain.simulation.position_sizer import PositionSizer
from app.domain.simulation.sized_order_source import SizedOrderSource

FLAT_POSITION = 0


class SizedOrderSourceBuilder:
    def __init__(
        self,
        sizer: PositionSizer,
        cost_model: CostModel,
        allow_negative_cash: bool = ALLOW_NEGATIVE_CASH_DEFAULT,
        execution_delay_days: int = EXECUTION_DELAY_DAYS,
    ) -> None:
        self._sizer = sizer
        self._cost_model = cost_model
        self._allow_negative_cash = allow_negative_cash
        self._execution_delay_days = execution_delay_days

    def build(self, symbol: str, target_positions: pd.Series) -> SizedOrderSource:
        executed = (
            target_positions.shift(self._execution_delay_days)
            .fillna(FLAT_POSITION)
            .astype(int)
            .to_frame(name=symbol)
        )
        return SizedOrderSource(executed, self._sizer, self._cost_model, self._allow_negative_cash)
