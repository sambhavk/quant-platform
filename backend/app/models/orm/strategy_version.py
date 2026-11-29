"""strategy_versions (S-7.5). Versions are never updated: the API has no PATCH
for them. The ordering of the periods is a database invariant; the size of the
purge gap between them is not, because it is counted in trading days and only
the calendar knows them (S-6.21)."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.orm.base import Base, IdentityMixin, TimestampMixin


class StrategyVersion(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "strategy_versions"
    __table_args__ = (
        UniqueConstraint(
            "strategy_id", "version_number", name="strategy_versions_strategy_id_version_number_key"
        ),
        CheckConstraint("version_number >= 1", name="version_number_positive"),
        CheckConstraint(
            "training_start IS NULL OR training_end > training_start", name="training_ordered"
        ),
        CheckConstraint(
            "validation_start IS NULL OR validation_end > validation_start",
            name="validation_ordered",
        ),
        CheckConstraint(
            "validation_start IS NULL OR training_end IS NULL OR validation_start > training_end",
            name="validation_after_training",
        ),
        Index("strategy_versions_strategy_idx", "strategy_id", text("version_number DESC")),
        Index(
            "strategy_versions_config_gin",
            "config",
            postgresql_using="gin",
            postgresql_ops={"config": "jsonb_path_ops"},
        ),
    )

    strategy_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("strategies.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    config_schema_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    resolved_parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    training_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    training_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    validation_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    validation_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    allow_short: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
