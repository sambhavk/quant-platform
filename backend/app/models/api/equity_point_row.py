"""One stored point of a run's equity curve (S-7.8)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class EquityPointRow:
    trade_date: date
    portfolio_value: Decimal
    benchmark_value: Decimal
    cash: Decimal
    drawdown: float
