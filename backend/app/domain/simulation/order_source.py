"""Where the simulator gets each bar's order from.

Two kinds of run need the same cash walk. One replays a share-delta frame
decided before the run started, such as the buy-and-hold benchmark. The
other sizes every order against the equity the account
holds at that bar, which cannot be known in advance. Both arrive through this
seam, so the per-bar cash and holdings loop, and the guards that protect it,
exist once.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from app.domain.simulation.bar_order_context import BarOrderContext


class OrderSource(ABC):
    @property
    @abstractmethod
    def symbols(self) -> tuple[str, ...]: ...

    @property
    @abstractmethod
    def order_bars(self) -> pd.Index:
        """The bars on which this source may place an order. The simulator
        requires a price for exactly these, so a bar that can never trade
        needs no price."""

    @abstractmethod
    def delta_for(self, context: BarOrderContext) -> int:
        """The signed share delta to execute on this bar, zero for no order.
        A short target returns a negative count, so a flip from short to long
        is one delta of twice the position."""
