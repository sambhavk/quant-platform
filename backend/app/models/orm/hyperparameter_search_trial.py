"""hyperparameter_search_trials (S-7.12): one row per combination evaluated.
Append-only, so no updated_at and no trigger. The per-repeat scores are kept
so the standard error is recomputable and auditable."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.orm.base import Base, CreatedAtMixin, IdentityMixin

SECONDS_PRECISION = 10
SECONDS_SCALE = 3


class HyperparameterSearchTrial(IdentityMixin, CreatedAtMixin, Base):
    __tablename__ = "hyperparameter_search_trials"
    __table_args__ = (
        CheckConstraint(
            "objective_standard_error IS NULL OR objective_standard_error >= 0",
            name="standard_error_non_negative",
        ),
        CheckConstraint("(objective_mean IS NULL) = (rank IS NULL)", name="rank_matches_mean"),
        Index(
            "hp_trials_combination_idx",
            "search_run_id",
            "hyperparameters",
            unique=True,
        ),
        Index(
            "hp_trials_recommended_idx",
            "search_run_id",
            unique=True,
            postgresql_where="is_recommended",
        ),
        Index("hp_trials_run_rank_idx", "search_run_id", "rank"),
    )

    search_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("hyperparameter_search_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    hyperparameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    objective_values: Mapped[list[float | None]] = mapped_column(JSONB, nullable=False)
    objective_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    objective_standard_error: Mapped[float | None] = mapped_column(Float, nullable=True)
    epochs_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_within_band: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_recommended: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fit_seconds: Mapped[Decimal] = mapped_column(
        Numeric(SECONDS_PRECISION, SECONDS_SCALE), nullable=False
    )
