"""daily_bars (S-7.3). The table name carries the timeframe deliberately
(D-12). Calendar membership is a composite foreign key, not a service
assertion, because the calendar alignment of R-3 must not be bypassable by a
direct insert."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.market import VENDOR_KEY_YFINANCE
from app.models.orm.base import Base, TimestampMixin

PRICE_PRECISION = 18
PRICE_SCALE = 6


def _price_column() -> Mapped[Decimal]:
    return mapped_column(Numeric(PRICE_PRECISION, PRICE_SCALE), nullable=False)


class DailyBar(TimestampMixin, Base):
    __tablename__ = "daily_bars"
    __table_args__ = (
        ForeignKeyConstraint(
            ["exchange_id", "trade_date"],
            ["trading_days.exchange_id", "trading_days.trade_date"],
            ondelete="RESTRICT",
            name="daily_bars_exchange_id_trade_date_fkey",
        ),
        CheckConstraint("high >= low", name="high_at_least_low"),
        CheckConstraint(
            '"open" > 0 AND high > 0 AND low > 0 AND close > 0', name="prices_positive"
        ),
        CheckConstraint("volume >= 0", name="volume_non_negative"),
        Index("daily_bars_trade_date_idx", "trade_date"),
        Index("daily_bars_symbol_date_idx", "symbol_id", text("trade_date DESC")),
        Index("daily_bars_exchange_date_idx", "exchange_id", "trade_date"),
    )

    symbol_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("symbols.id", ondelete="CASCADE"), primary_key=True
    )
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True)
    open: Mapped[Decimal] = _price_column()
    high: Mapped[Decimal] = _price_column()
    low: Mapped[Decimal] = _price_column()
    close: Mapped[Decimal] = _price_column()
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_filled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    vendor_key: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=VENDOR_KEY_YFINANCE
    )
    exchange_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
