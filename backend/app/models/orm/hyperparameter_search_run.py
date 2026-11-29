"""hyperparameter_search_runs (S-7.12): one row per executed search. The
training and validation dates are snapshotted from the version, so a later
version edit cannot rewrite what a search measured, and
standard_error_multiple is snapshotted so a constant change cannot
retroactively move an old band."""

from __future__ import annotations

from datetime import date

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.orm.base import Base, IdentityMixin, TimestampMixin


class HyperparameterSearchRun(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "hyperparameter_search_runs"
    __table_args__ = (
        CheckConstraint("repeat_count >= 1", name="repeat_count_positive"),
        CheckConstraint("candidate_count >= 1", name="candidate_count_positive"),
        CheckConstraint("validation_end > validation_start", name="validation_ordered"),
        CheckConstraint("validation_start > training_end", name="validation_after_training"),
        Index("hp_search_runs_version_idx", "strategy_version_id", text("created_at DESC")),
        Index("hyperparameter_search_runs_job_id_idx", "job_id"),
        Index("hyperparameter_search_runs_recommended_trial_id_idx", "recommended_trial_id"),
    )

    strategy_version_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("strategy_versions.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    learner_key: Mapped[str] = mapped_column(Text, nullable=False)
    search_key: Mapped[str] = mapped_column(Text, nullable=False)
    objective_key: Mapped[str] = mapped_column(Text, nullable=False)
    training_start: Mapped[date] = mapped_column(Date, nullable=False)
    training_end: Mapped[date] = mapped_column(Date, nullable=False)
    validation_start: Mapped[date] = mapped_column(Date, nullable=False)
    validation_end: Mapped[date] = mapped_column(Date, nullable=False)
    repeat_count: Mapped[int] = mapped_column(Integer, nullable=False)
    candidate_count: Mapped[int] = mapped_column(Integer, nullable=False)
    abandoned_early: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    standard_error_multiple: Mapped[float] = mapped_column(Float, nullable=False)
    recommended_trial_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("hyperparameter_search_trials.id", ondelete="SET NULL"),
        nullable=True,
    )
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
