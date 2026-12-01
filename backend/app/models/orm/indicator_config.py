"""indicator_configs (S-25.2 G-1).

One stored configuration of one indicator. A configuration is never updated:
changing a parameter saves the next version number and makes it active, so a
strategy version pinned to an older one keeps exactly the parameters it was
built with and its past runs stay valid.

The partial unique index is what makes "one active configuration per
indicator" a database invariant rather than a service convention, the same
shape trained_models uses for one active artifact per strategy version.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.indicators import PLOT_AXES
from app.models.orm.base import Base, IdentityMixin, TimestampMixin

PLUGIN_KEY_LENGTH = 64
_ALLOWED_AXES = ", ".join(f"'{axis}'" for axis in PLOT_AXES)


class IndicatorConfig(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "indicator_configs"
    __table_args__ = (
        UniqueConstraint(
            "indicator_key",
            "version_number",
            name="indicator_configs_indicator_key_version_number_key",
        ),
        CheckConstraint("version_number >= 1", name="version_number_positive"),
        CheckConstraint("warmup_bars >= 0", name="warmup_bars_not_negative"),
        CheckConstraint(f"plot_axis IN ({_ALLOWED_AXES})", name="plot_axis_known"),
        Index(
            "indicator_configs_active_idx",
            "indicator_key",
            unique=True,
            postgresql_where=text("is_active"),
        ),
    )

    indicator_key: Mapped[str] = mapped_column(String(PLUGIN_KEY_LENGTH), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    plot_axis: Mapped[str] = mapped_column(String(PLUGIN_KEY_LENGTH), nullable=False)
    warmup_bars: Mapped[int] = mapped_column(Integer, nullable=False)
    reading_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    caveat_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
