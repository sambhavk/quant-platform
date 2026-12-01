"""jobs.progress_detail, for the counters the Jobs screen prints

Revision ID: 0009_job_progress_detail
Revises: 0008_symbol_last_used

S-25.2 G-5. `jobs.progress` is one float, and the screens print "trial 11 / 15
· fit 53 / 75": a fraction cannot say how many of what are done. The counters
are a document rather than four columns, because every job type counts
different things and only the job type that wrote them can read them.

Nullable with no default: a job that reports no detail has none, and an empty
document would claim it reported counters that were all zero.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_job_progress_detail"
down_revision: str | None = "0008_symbol_last_used"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "jobs"
COLUMN = "progress_detail"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column(COLUMN, postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column(TABLE, COLUMN)
