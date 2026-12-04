"""Orders decided before the run and replayed unchanged.

A pre-decided order set, such as the buy-and-hold benchmark, is a complete
share-delta frame, so nothing about it is path dependent and nothing is
re-sized: what the frame says is what the simulator is asked to fill, and an
unaffordable order is refused rather than trimmed.
"""

from __future__ import annotations

from typing import cast

import pandas as pd

from app.domain.simulation.bar_order_context import BarOrderContext
from app.domain.simulation.order_source import OrderSource

NO_DELTA = 0


class RecordedOrderSource(OrderSource):
    def __init__(self, trades: pd.DataFrame) -> None:
        self._trades = trades
        self._order_bars = trades.index[(trades != NO_DELTA).any(axis=1)]

    @property
    def symbols(self) -> tuple[str, ...]:
        return tuple(str(column) for column in self._trades.columns)

    @property
    def order_bars(self) -> pd.Index:
        return self._order_bars

    def delta_for(self, context: BarOrderContext) -> int:
        return int(cast(int, self._trades.at[context.bar, context.symbol]))
