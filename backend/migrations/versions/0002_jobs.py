"""jobs and its partial indexes

Revision ID: 0002_jobs
Revises: 0001_core_market_data
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.constants.jobs import JOB_STATUS_QUEUED

revision: str = "0002_jobs"
down_revision: str | None = "0001_core_market_data"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TRIGGER = """
CREATE TRIGGER jobs_set_updated_at
BEFORE UPDATE ON jobs
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
"""


def upgrade() -> None:
    op.create_table(
        "jobs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("job_type", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default=JOB_STATUS_QUEUED, nullable=False),
        sa.Column("payload", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("result", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("progress", sa.Float(), server_default="0", nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=True),
        sa.Column("worker_id", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cancel_requested", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')",
            name="jobs_status_check",
        ),
        sa.CheckConstraint("progress BETWEEN 0 AND 1", name="jobs_progress_fraction_check"),
        sa.CheckConstraint("attempt_count >= 0", name="jobs_attempt_count_non_negative_check"),
        sa.CheckConstraint(
            "(status IN ('succeeded', 'failed', 'cancelled')) = (finished_at IS NOT NULL)",
            name="jobs_finished_at_matches_status_check",
        ),
        sa.PrimaryKeyConstraint("id", name="jobs_pkey"),
    )
    op.create_index(
        "jobs_idempotency_idx",
        "jobs",
        ["job_type", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('queued', 'running') AND idempotency_key IS NOT NULL"
        ),
    )
    op.create_index(
        "jobs_claim_idx",
        "jobs",
        ["job_type", "created_at"],
        postgresql_where=sa.text("status = 'queued'"),
    )
    op.create_index("jobs_status_created_idx", "jobs", ["status", sa.text("created_at DESC")])
    op.execute(TRIGGER)

    # data_sync_runs.job_id was created in 0001, before jobs existed.
    op.create_foreign_key(
        "data_sync_runs_job_id_fkey",
        "data_sync_runs",
        "jobs",
        ["job_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("data_sync_runs_job_id_idx", "data_sync_runs", ["job_id"])


def downgrade() -> None:
    op.drop_index("data_sync_runs_job_id_idx", table_name="data_sync_runs")
    op.drop_constraint("data_sync_runs_job_id_fkey", "data_sync_runs", type_="foreignkey")
    op.drop_table("jobs")
