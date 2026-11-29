"""One stored trade of a run (S-7.8).

`symbol` comes from the join rather than the identifier, because every reader
of a trade log wants the ticker and none of them wants a surrogate key.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any


@dataclass(frozen=True, slots=True)
class TradeRow:
    id: int
    backtest_run_id: int
    trade_date: date
    symbol: str
    side: str
    shares: int
    price: Decimal
    cost_total: Decimal
    cash_after: Decimal
    position_after: int
    cost_breakdown: dict[str, Any] = field(default_factory=dict)
