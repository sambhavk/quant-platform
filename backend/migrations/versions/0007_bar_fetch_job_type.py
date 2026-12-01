"""rename the market_data_sync job type to bar_fetch

Revision ID: 0007_bar_fetch_job_type
Revises: 0006_indicator_configs

S-25.2 G-2. The lazy plot path and the manual sync escape hatch enqueue the
same vendor fetch, so the type is named after what it does rather than after
the screen that used to be its only caller.

jobs.job_type deliberately carries no CHECK (S-24.0): the legal set is the
handler registry's key space. That makes this a data-only revision - the rows
already queued or finished under the old name have to move, or the worker
would never pick them up again and the Jobs screen would show a type no
registry resolves.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_bar_fetch_job_type"
down_revision: str | None = "0006_indicator_configs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_JOB_TYPE = "market_data_sync"
NEW_JOB_TYPE = "bar_fetch"
RENAME = "UPDATE jobs SET job_type = :to_type WHERE job_type = :from_type"


def upgrade() -> None:
    op.get_bind().execute(
        sa.text(RENAME), {"from_type": OLD_JOB_TYPE, "to_type": NEW_JOB_TYPE}
    )


def downgrade() -> None:
    op.get_bind().execute(
        sa.text(RENAME), {"from_type": NEW_JOB_TYPE, "to_type": OLD_JOB_TYPE}
    )
