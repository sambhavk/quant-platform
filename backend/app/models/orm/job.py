"""jobs (S-7.9). job_type is a JobHandlerRegistry key validated at enqueue
time, not a CHECK, so a new job type needs no migration (S-24.17)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.jobs import JOB_STATUS_QUEUED, JOB_STATUSES, TERMINAL_JOB_STATUSES
from app.models.orm.base import Base, IdentityMixin, TimestampMixin

_STATUS_LIST = ", ".join(f"'{status}'" for status in JOB_STATUSES)
_TERMINAL_LIST = ", ".join(f"'{status}'" for status in TERMINAL_JOB_STATUSES)
_CLAIMABLE_LIST = "'queued', 'running'"


class Job(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(f"status IN ({_STATUS_LIST})", name="status"),
        CheckConstraint("progress BETWEEN 0 AND 1", name="progress_fraction"),
        CheckConstraint("attempt_count >= 0", name="attempt_count_non_negative"),
        CheckConstraint(
            f"(status IN ({_TERMINAL_LIST})) = (finished_at IS NOT NULL)",
            name="finished_at_matches_status",
        ),
        Index(
            "jobs_idempotency_idx",
            "job_type",
            "idempotency_key",
            unique=True,
            postgresql_where=text(f"status IN ({_CLAIMABLE_LIST}) AND idempotency_key IS NOT NULL"),
        ),
        Index(
            "jobs_claim_idx",
            "job_type",
            "created_at",
            postgresql_where=text("status = 'queued'"),
        ),
        Index("jobs_status_created_idx", "status", text("created_at DESC")),
    )

    job_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=JOB_STATUS_QUEUED)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    progress: Mapped[float] = mapped_column(Float, nullable=False, server_default="0")
    # What the fraction cannot say: how many of what are done. Each job type
    # writes its own counters and only it reads them back (S-25.2 G-5).
    progress_detail: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    worker_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
