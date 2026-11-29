"""backtest_trades (S-7.8): one row per executed order, with the cost
breakdown kept so a charge can be explained after the fact."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.simulation import TRADE_SIDES
from app.models.orm.base import Base, IdentityMixin, TimestampMixin

PRICE_PRECISION = 18
PRICE_SCALE = 6
CASH_PRECISION = 18
CASH_SCALE = 4
_SIDE_LIST = ", ".join(f"'{side}'" for side in TRADE_SIDES)


class BacktestTrade(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "backtest_trades"
    __table_args__ = (
        CheckConstraint(f"side IN ({_SIDE_LIST})", name="side"),
        CheckConstraint("shares > 0", name="shares_positive"),
        CheckConstraint("price > 0", name="price_positive"),
        CheckConstraint("cost_total >= 0", name="cost_total_non_negative"),
        Index("backtest_trades_run_date_idx", "backtest_run_id", "trade_date"),
        Index("backtest_trades_symbol_id_idx", "symbol_id"),
    )

    backtest_run_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False
    )
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    symbol_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("symbols.id", ondelete="RESTRICT"), nullable=False
    )
    side: Mapped[str] = mapped_column(Text, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(PRICE_PRECISION, PRICE_SCALE), nullable=False)
    cost_total: Mapped[Decimal] = mapped_column(Numeric(CASH_PRECISION, CASH_SCALE), nullable=False)
    cost_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    cash_after: Mapped[Decimal] = mapped_column(Numeric(CASH_PRECISION, CASH_SCALE), nullable=False)
    position_after: Mapped[int] = mapped_column(Integer, nullable=False)
