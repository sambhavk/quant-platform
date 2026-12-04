"""bar_adjustment_spans: what basis a fetched span of bars was adjusted on

Revision ID: 0011_bar_adjustment_spans
Revises: 0010_run_simulation_config

Defect A1. Bars arrive adjusted as of the moment they are fetched, and
coverage only ever fetches spans outside the stored first and last date, so a
span is never re-fetched. After a split or a large dividend the newly appended
bars are on the new basis and the older stored ones on the old: a fake price
step and a fake return at the join, with nothing in the schema able to say so.

Add-only, and nothing is backfilled. The basis a past fetch used cannot be
recovered, so a symbol with no row here reads back as "no basis recorded"
rather than as a default - which is the honest answer for every bar written
before this revision.

Append-only provenance, so created_at and no updated_at: there is no trigger
to install.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_bar_adjustment_spans"
down_revision: str | None = "0010_run_simulation_config"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "bar_adjustment_spans"
ADJUSTMENT_BASES = ("auto_adjusted", "as_traded", "unknown")
_BASIS_LIST = ", ".join(f"'{basis}'" for basis in ADJUSTMENT_BASES)
CLOSE_TYPE = sa.Numeric(18, 6)


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("symbol_id", sa.BigInteger(), nullable=False),
        sa.Column("vendor_key", sa.Text(), nullable=False),
        sa.Column("adjustment_basis", sa.Text(), nullable=False),
        sa.Column("span_start_date", sa.Date(), nullable=False),
        sa.Column("span_end_date", sa.Date(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("join_date", sa.Date(), nullable=True),
        sa.Column("join_close_before", CLOSE_TYPE, nullable=True),
        sa.Column("join_close_after", CLOSE_TYPE, nullable=True),
        sa.Column(
            "is_join_discontinuous", sa.Boolean(), server_default="false", nullable=False
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            f"adjustment_basis IN ({_BASIS_LIST})",
            name=f"{TABLE}_adjustment_basis_check",
        ),
        sa.CheckConstraint(
            "span_end_date >= span_start_date", name=f"{TABLE}_span_not_inverted_check"
        ),
        sa.CheckConstraint(
            "join_close_before IS NULL OR join_close_before > 0",
            name=f"{TABLE}_join_close_before_positive_check",
        ),
        sa.CheckConstraint(
            "join_close_after IS NULL OR join_close_after > 0",
            name=f"{TABLE}_join_close_after_positive_check",
        ),
        sa.ForeignKeyConstraint(
            ["symbol_id"], ["symbols.id"], name=f"{TABLE}_symbol_id_fkey", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=f"{TABLE}_pkey"),
    )
    op.create_index(
        f"{TABLE}_symbol_fetched_idx", TABLE, ["symbol_id", sa.text("fetched_at DESC")]
    )
    op.create_index(
        f"{TABLE}_discontinuous_idx",
        TABLE,
        ["symbol_id"],
        postgresql_where=sa.text("is_join_discontinuous"),
    )


def downgrade() -> None:
    op.drop_index(f"{TABLE}_discontinuous_idx", table_name=TABLE)
    op.drop_index(f"{TABLE}_symbol_fetched_idx", table_name=TABLE)
    op.drop_table(TABLE)
