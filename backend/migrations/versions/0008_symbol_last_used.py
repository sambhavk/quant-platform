"""symbols.last_used_at, for the Tickers table's Last used column

Revision ID: 0008_symbol_last_used
Revises: 0007_bar_fetch_job_type

S-25.2 G-3. The Tickers screen prints when a symbol was last worked with, and
nothing stored answers that: a symbol's rows say when its bars were fetched,
not when somebody last plotted or ran it.

Nullable with no default and no backfill, because "never used" is a real state
the column has to be able to say: a symbol resolved into the universe and not
touched since is exactly what the screen wants to show as blank. A backfill
from created_at would make every existing row look recently used.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_symbol_last_used"
down_revision: str | None = "0007_bar_fetch_job_type"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "symbols"
COLUMN = "last_used_at"


def upgrade() -> None:
    """No index: the Tickers list orders by ticker and filters on activity and
    name, so nothing reads this column in a WHERE or an ORDER BY, while every
    plot and every run submission writes it. An index here would cost writes
    and serve no query."""
    op.add_column(TABLE, sa.Column(COLUMN, sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column(TABLE, COLUMN)
