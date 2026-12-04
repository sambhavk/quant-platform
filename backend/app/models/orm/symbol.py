"""symbols: one row per tradable instrument on an exchange, with its vendor mapping."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.market import INSTRUMENT_KINDS, VENDOR_KEY_YFINANCE
from app.models.orm.base import Base, IdentityMixin, TimestampMixin

_INSTRUMENT_KIND_LIST = ", ".join(f"'{kind}'" for kind in INSTRUMENT_KINDS)


class Symbol(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "symbols"
    __table_args__ = (
        UniqueConstraint("exchange_id", "symbol", name="symbols_exchange_id_symbol_key"),
        UniqueConstraint(
            "vendor_key", "vendor_symbol", name="symbols_vendor_key_vendor_symbol_key"
        ),
        CheckConstraint("symbol = upper(symbol)", name="symbol_upper"),
        CheckConstraint(f"instrument_kind IN ({_INSTRUMENT_KIND_LIST})", name="instrument_kind"),
        Index(
            "symbols_exchange_active_idx",
            "exchange_id",
            "is_active",
            postgresql_where="is_active",
        ),
    )

    symbol: Mapped[str] = mapped_column(Text, nullable=False)
    vendor_symbol: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str | None] = mapped_column(Text, nullable=True)
    exchange_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("exchanges.id", ondelete="RESTRICT"), nullable=False
    )
    vendor_key: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=VENDOR_KEY_YFINANCE
    )
    instrument_kind: Mapped[str] = mapped_column(Text, nullable=False, server_default="equity")
    listed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
