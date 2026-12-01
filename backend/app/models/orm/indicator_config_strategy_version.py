"""indicator_configs_strategy_versions (S-25.2 G-1).

Which stored indicator configuration each strategy version is pinned to, and
under which feature column name. Written in the same transaction as the
version row, by the repository that owns that transaction.

It exists so three screens are one query each instead of a jsonb scan: the
registry's "pinned by" count, the indicator's Strategies tab, and the RESTRICT
that stops a configuration a strategy still uses from being deleted.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.orm.base import Base, CreatedAtMixin

COLUMN_NAME_LENGTH = 128


class IndicatorConfigStrategyVersion(CreatedAtMixin, Base):
    __tablename__ = "indicator_configs_strategy_versions"
    __table_args__ = (
        Index(
            "indicator_configs_strategy_versions_strategy_version_id_idx",
            "strategy_version_id",
        ),
    )

    indicator_config_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("indicator_configs.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    strategy_version_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("strategy_versions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    column_name: Mapped[str] = mapped_column(String(COLUMN_NAME_LENGTH), primary_key=True)
