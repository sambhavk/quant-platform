"""trained_models (S-7.6). learner_key is a LearnerRegistry key validated by
the registry, not by a CHECK, so a fifth model family needs no migration
(R-18). selection_mode and fitted_on are closed design domains and keep
theirs."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.search import FITTED_ON_VALUES, SELECTION_MODES
from app.models.orm.base import Base, IdentityMixin, TimestampMixin

SHA256_HEX_LENGTH = 64
SECONDS_PRECISION = 10
SECONDS_SCALE = 3
_SELECTION_MODE_LIST = ", ".join(f"'{mode}'" for mode in SELECTION_MODES)
_FITTED_ON_LIST = ", ".join(f"'{value}'" for value in FITTED_ON_VALUES)


class TrainedModel(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "trained_models"
    __table_args__ = (
        CheckConstraint("trained_rows > 0", name="trained_rows_positive"),
        CheckConstraint(f"selection_mode IN ({_SELECTION_MODE_LIST})", name="selection_mode"),
        CheckConstraint(f"fitted_on IN ({_FITTED_ON_LIST})", name="fitted_on"),
        UniqueConstraint(
            "artifact_sha256",
            "strategy_version_id",
            name="trained_models_artifact_sha256_strategy_version_id_key",
        ),
        Index(
            "trained_models_active_version_idx",
            "strategy_version_id",
            unique=True,
            postgresql_where="superseded_at IS NULL",
        ),
        Index("trained_models_strategy_version_id_idx", "strategy_version_id"),
        Index("trained_models_job_id_idx", "job_id"),
        Index("trained_models_search_run_id_idx", "search_run_id"),
        Index("trained_models_selected_trial_id_idx", "selected_trial_id"),
    )

    strategy_version_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("strategy_versions.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    learner_key: Mapped[str] = mapped_column(Text, nullable=False)
    artifact_path: Mapped[str] = mapped_column(Text, nullable=False)
    artifact_sha256: Mapped[str] = mapped_column(String(SHA256_HEX_LENGTH), nullable=False)
    artifact_format_version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="1"
    )
    feature_columns: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    buy_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    sell_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    trained_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    search_run_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("hyperparameter_search_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    selected_trial_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("hyperparameter_search_trials.id", ondelete="SET NULL"),
        nullable=True,
    )
    selection_mode: Mapped[str] = mapped_column(Text, nullable=False)
    fitted_on: Mapped[str] = mapped_column(Text, nullable=False)
    hyperparameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    training_seconds: Mapped[Decimal] = mapped_column(
        Numeric(SECONDS_PRECISION, SECONDS_SCALE), nullable=False
    )
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
