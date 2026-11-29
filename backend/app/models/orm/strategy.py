"""strategies (S-7.5). Archiving is soft, because a run must keep resolving
the strategy it was produced from."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.orm.base import Base, IdentityMixin, TimestampMixin

STRATEGY_KIND_MANUAL = "manual"
STRATEGY_KIND_ML = "ml"
STRATEGY_KINDS = (STRATEGY_KIND_MANUAL, STRATEGY_KIND_ML)
_KIND_LIST = ", ".join(f"'{kind}'" for kind in STRATEGY_KINDS)


class Strategy(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "strategies"
    __table_args__ = (
        CheckConstraint(f"kind IN ({_KIND_LIST})", name="kind"),
        Index(
            "strategies_active_name_idx",
            "name",
            unique=True,
            postgresql_where="archived_at IS NULL",
        ),
        Index("strategies_symbol_id_idx", "symbol_id"),
        Index("strategies_current_version_id_idx", "current_version_id"),
    )

    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    symbol_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("symbols.id", ondelete="RESTRICT"), nullable=False
    )
    current_version_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey(
            "strategy_versions.id", ondelete="SET NULL", deferrable=True, initially="DEFERRED"
        ),
        nullable=True,
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
