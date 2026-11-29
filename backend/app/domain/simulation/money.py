"""The one float-to-Decimal boundary of the simulation (S-6.13).

Prices arrive as float64 from pandas and all money is Decimal, so the
conversion happens here and nowhere else: str() first, because
Decimal(float) carries the binary representation error into the charge.
"""

from __future__ import annotations

from decimal import Decimal


def to_money(value: float) -> Decimal:
    return Decimal(str(value))


def notional(shares: int, price: float) -> Decimal:
    return Decimal(shares) * to_money(price)
