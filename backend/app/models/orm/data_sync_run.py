"""data_sync_runs (S-7.4): the audit row one symbol sync writes."""

from __future__ import annotations

from datetime import date

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.jobs import JOB_STATUS_FAILED, JOB_STATUS_SUCCEEDED
from app.models.orm.base import Base, IdentityMixin, TimestampMixin

SYNC_STATUSES = (JOB_STATUS_SUCCEEDED, JOB_STATUS_FAILED)
_SYNC_STATUS_LIST = ", ".join(f"'{status}'" for status in SYNC_STATUSES)


class DataSyncRun(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "data_sync_runs"
    __table_args__ = (
        CheckConstraint(f"status IN ({_SYNC_STATUS_LIST})", name="status"),
        CheckConstraint(
            "bars_inserted >= 0 AND bars_updated >= 0 AND missing_trading_days >= 0",
            name="counts_non_negative",
        ),
        Index("data_sync_runs_symbol_created_idx", "symbol_id", text("created_at DESC")),
        Index("data_sync_runs_job_id_idx", "job_id"),
    )

    job_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    symbol_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("symbols.id", ondelete="CASCADE"), nullable=False
    )
    requested_start: Mapped[date] = mapped_column(Date, nullable=False)
    requested_end: Mapped[date] = mapped_column(Date, nullable=False)
    bars_inserted: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    bars_updated: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    missing_trading_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(Text, nullable=False)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
