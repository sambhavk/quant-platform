"""The one place the cash effect of a fill is written down.

The simulator debits the ledger with it and a sizing rule asks it whether an
order would overdraw the account, so there is exactly one formula for what a
trade does to cash. A second copy would let the affordability check and the
ledger disagree, and that disagreement would surface as a refused run.

Everything here is Decimal. The caller turns the bar's close into a signed
notional first, so the float64 a bar arrives as never reaches the ledger.
"""

from __future__ import annotations

from decimal import Decimal


def cash_after_trade(cash: Decimal, delta_notional: Decimal, cost_total: Decimal) -> Decimal:
    """delta_notional carries the sign of the order, so a buy spends it and a
    sell receives it; the charge is subtracted either way rather than signed,
    because a trade is never paid for by its own costs."""
    return cash - delta_notional - cost_total
