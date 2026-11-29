"""backtest_equity_points (S-7.8): high-volume, append-only, no surrogate key
and no updated_at. Written in batches of EQUITY_INSERT_BATCH_SIZE."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import BigInteger, Date, Float, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.models.orm.base import Base

VALUE_PRECISION = 18
VALUE_SCALE = 4


def _value_column() -> Mapped[Decimal]:
    return mapped_column(Numeric(VALUE_PRECISION, VALUE_SCALE), nullable=False)


class BacktestEquityPoint(Base):
    __tablename__ = "backtest_equity_points"

    backtest_run_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("backtest_runs.id", ondelete="CASCADE"), primary_key=True
    )
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True)
    portfolio_value: Mapped[Decimal] = _value_column()
    benchmark_value: Mapped[Decimal] = _value_column()
    cash: Mapped[Decimal] = _value_column()
    drawdown: Mapped[float] = mapped_column(Float, nullable=False)
