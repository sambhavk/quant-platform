"""strategies and strategy_versions

Revision ID: 0003_strategies
Revises: 0002_jobs
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_strategies"
down_revision: str | None = "0002_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TRIGGER_TEMPLATE = """
CREATE TRIGGER {table}_set_updated_at
BEFORE UPDATE ON {table}
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
"""


def upgrade() -> None:
    op.create_table(
        "strategies",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("symbol_id", sa.BigInteger(), nullable=False),
        sa.Column("current_version_id", sa.BigInteger(), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind IN ('manual', 'ml')", name="strategies_kind_check"),
        sa.ForeignKeyConstraint(
            ["symbol_id"], ["symbols.id"], name="strategies_symbol_id_fkey", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="strategies_pkey"),
    )
    op.create_index(
        "strategies_active_name_idx",
        "strategies",
        ["name"],
        unique=True,
        postgresql_where=sa.text("archived_at IS NULL"),
    )
    op.create_index("strategies_symbol_id_idx", "strategies", ["symbol_id"])

    op.create_table(
        "strategy_versions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("strategy_id", sa.BigInteger(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("config_schema_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("config", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("resolved_parameters", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("training_start", sa.Date(), nullable=True),
        sa.Column("training_end", sa.Date(), nullable=True),
        sa.Column("allow_short", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("version_number >= 1", name="strategy_versions_version_number_positive_check"),
        sa.CheckConstraint(
            "training_start IS NULL OR training_end > training_start",
            name="strategy_versions_training_ordered_check",
        ),
        sa.ForeignKeyConstraint(
            ["strategy_id"],
            ["strategies.id"],
            name="strategy_versions_strategy_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="strategy_versions_pkey"),
        sa.UniqueConstraint(
            "strategy_id", "version_number", name="strategy_versions_strategy_id_version_number_key"
        ),
    )
    op.create_index(
        "strategy_versions_strategy_idx",
        "strategy_versions",
        ["strategy_id", sa.text("version_number DESC")],
    )
    op.create_index(
        "strategy_versions_config_gin",
        "strategy_versions",
        ["config"],
        postgresql_using="gin",
        postgresql_ops={"config": "jsonb_path_ops"},
    )

    # Declared after strategy_versions exists; deferrable so a strategy and its
    # first version can be inserted in either order inside one transaction.
    op.create_foreign_key(
        "strategies_current_version_id_fkey",
        "strategies",
        "strategy_versions",
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_index("strategies_current_version_id_idx", "strategies", ["current_version_id"])

    for table in ("strategies", "strategy_versions"):
        op.execute(TRIGGER_TEMPLATE.format(table=table))


def downgrade() -> None:
    op.drop_index("strategies_current_version_id_idx", table_name="strategies")
    op.drop_constraint("strategies_current_version_id_fkey", "strategies", type_="foreignkey")
    op.drop_table("strategy_versions")
    op.drop_table("strategies")
