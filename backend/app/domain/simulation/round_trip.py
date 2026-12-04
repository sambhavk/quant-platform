"""One closed position: an entry fill matched against an exit fill.

A round trip is a first-class domain value rather than an intermediate of
whichever metric asked for it, because the exposure, turnover, win/loss and
profit-factor metrics all read the same pairing. It carries both a gross
profit (price difference only) and a net profit (after the entry and exit
charges allocated to the matched shares), so a metric never has to decide
which costs belonged to which trip.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class RoundTrip:
    symbol: str
    direction: str
    shares: int
    entry_date: date
    exit_date: date
    entry_price: Decimal
    exit_price: Decimal
    cost_basis: Decimal
    gross_profit: Decimal
    costs: Decimal
    net_profit: Decimal
