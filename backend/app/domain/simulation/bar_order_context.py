"""What an order source is told about the bar it is asked to trade on.

It arrives as one record rather than as six positional arguments, because
every sizing rule reads a different subset of it: a fixed share count ignores
all of it, a capital fraction reads the equity and the price, and a future
volatility target would read more. The simulator then does not grow a
parameter each time a rule arrives.
"""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class BarOrderContext:
    """close is the bar's closing price, as float64 is what a bar arrives as
    from pandas; every money field here is Decimal. equity is cash plus
    holdings marked at this bar, before the bar's own order, and cash and
    held_shares are the ledger as it stands at that moment."""

    bar: Hashable
    symbol: str
    close: float
    equity: Decimal
    cash: Decimal
    held_shares: int
