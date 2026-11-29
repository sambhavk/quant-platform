"""trading_days (S-7.2): one row per session, immutable, no surrogate key.
The primary key (exchange_id, trade_date) serves every range scan."""

from __future__ import annotations

from datetime import date

from sqlalchemy import BigInteger, Date, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.orm.base import Base, CreatedAtMixin


class TradingDay(CreatedAtMixin, Base):
    __tablename__ = "trading_days"

    exchange_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("exchanges.id", ondelete="CASCADE"), primary_key=True
    )
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True)
    source_symbol: Mapped[str] = mapped_column(Text, nullable=False)
