"""backtest_runs.simulation_config, the rest of what a run was frozen with

Revision ID: 0010_run_simulation_config
Revises: 0009_job_progress_detail

S-25.2 G-7. The run screen's Configuration tab prints Round lot, Execution
delay, Indicator versions and Model artifact digest under "Frozen at submit
time", and none of them was stored: a run read a year later could not say
which indicator configurations it used or which artifact it loaded.

One jsonb column rather than six typed ones, because none of these is ever
filtered, sorted or joined on - they are displayed, and only together. NOT
NULL with an empty default so existing rows read as "nothing recorded" rather
than as null-versus-empty ambiguity.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010_run_simulation_config"
down_revision: str | None = "0009_job_progress_detail"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "backtest_runs"
COLUMN = "simulation_config"
EMPTY_DOCUMENT = "'{}'::jsonb"


def upgrade() -> None:
    op.add_column(
        TABLE,
        sa.Column(
            COLUMN,
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text(EMPTY_DOCUMENT),
        ),
    )


def downgrade() -> None:
    op.drop_column(TABLE, COLUMN)
