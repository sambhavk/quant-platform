"""bar_adjustment_spans: one row per span of bars fetched from a
vendor, saying under which adjustment basis and at what moment it arrived.

Append-only provenance, so there is no updated_at: a span that was fetched is
a fact about the past. Bars written before this table existed have no row
here, which is why a reader must report the basis as absent rather than as a
default - no history is backfilled, because the basis a past fetch used cannot
be recovered.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.price_adjustment import ADJUSTMENT_BASES
from app.models.orm.base import Base, CreatedAtMixin, IdentityMixin

CLOSE_PRECISION = 18
CLOSE_SCALE = 6
_BASIS_LIST = ", ".join(f"'{basis}'" for basis in ADJUSTMENT_BASES)


def _join_close_column() -> Mapped[Decimal | None]:
    return mapped_column(Numeric(CLOSE_PRECISION, CLOSE_SCALE), nullable=True)


class BarAdjustmentSpan(IdentityMixin, CreatedAtMixin, Base):
    __tablename__ = "bar_adjustment_spans"
    __table_args__ = (
        CheckConstraint(f"adjustment_basis IN ({_BASIS_LIST})", name="adjustment_basis"),
        CheckConstraint("span_end_date >= span_start_date", name="span_not_inverted"),
        CheckConstraint(
            "join_close_before IS NULL OR join_close_before > 0", name="join_close_before_positive"
        ),
        CheckConstraint(
            "join_close_after IS NULL OR join_close_after > 0", name="join_close_after_positive"
        ),
        Index("bar_adjustment_spans_symbol_fetched_idx", "symbol_id", text("fetched_at DESC")),
        Index(
            "bar_adjustment_spans_discontinuous_idx",
            "symbol_id",
            postgresql_where=text("is_join_discontinuous"),
        ),
    )

    symbol_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("symbols.id", ondelete="CASCADE"), nullable=False
    )
    vendor_key: Mapped[str] = mapped_column(Text, nullable=False)
    adjustment_basis: Mapped[str] = mapped_column(Text, nullable=False)
    span_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    span_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Null for a span with nothing to join to: a symbol's first fetch, a hole
    # refetched inside the stored range, or an explicit full-history refetch.
    join_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    join_close_before: Mapped[Decimal | None] = _join_close_column()
    join_close_after: Mapped[Decimal | None] = _join_close_column()
    is_join_discontinuous: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
