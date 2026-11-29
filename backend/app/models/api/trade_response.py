"""One executed trade as the API returns it (S-8.6)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.api.trade_row import TradeRow


class TradeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    trade_date: date
    symbol: str
    side: str
    shares: int
    price: Decimal
    cost_total: Decimal
    cash_after: Decimal
    position_after: int
    cost_breakdown: dict[str, Any] = {}

    @classmethod
    def from_row(cls, row: TradeRow) -> TradeResponse:
        return cls(
            id=row.id,
            trade_date=row.trade_date,
            symbol=row.symbol,
            side=row.side,
            shares=row.shares,
            price=row.price,
            cost_total=row.cost_total,
            cash_after=row.cash_after,
            position_after=row.position_after,
            cost_breakdown=row.cost_breakdown,
        )
