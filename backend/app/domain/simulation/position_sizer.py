"""How many shares one unit of target position is worth.

Separating sizing from the trade builder is what lets a volatility-target or
fixed-share rule arrive as one new file, with the delay and the diff idiom
unchanged.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal

from app.constants.simulation import DEFAULT_ROUND_LOT
from app.domain.indicators.parameter_spec import ParameterSpec


class PositionSizer(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @property
    @abstractmethod
    def parameters(self) -> tuple[ParameterSpec, ...]: ...

    @property
    def round_lot(self) -> int:
        """The quantum this sizer deals in. Exposed because an order that the
        account cannot pay for is clamped down to a smaller target, and the
        clamped target has to stay a whole number of lots. A rule with no lot
        of its own deals in single shares."""
        return DEFAULT_ROUND_LOT

    @abstractmethod
    def shares_for_position(self, position: int, price: float, capital: Decimal) -> int:
        """The signed share count the position implies, including the sign of
        position itself, so a short target returns a negative count.

        capital is the equity the account holds at the bar the order is placed
        on, not the capital the run started with: sizing against the opening
        balance for the whole run froze one share count at one stale price."""
