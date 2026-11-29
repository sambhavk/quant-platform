"""validation period, the three-period domain and the hyperparameter search tables

Revision ID: 0005_validation_period_and_search
Revises: 0004_models_and_runs

The revision name 0005_parameter_tuning is retired and not reused (S-7.10):
objective-based parameter optimization is deferred out of Phase 1.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.constants.search import FITTED_ON_TRAINING_AND_VALIDATION

revision: str = "0005_validation_period_and_search"
down_revision: str | None = "0004_models_and_runs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TRIGGER = """
CREATE TRIGGER hyperparameter_search_runs_set_updated_at
BEFORE UPDATE ON hyperparameter_search_runs
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
"""

PERIOD_CHECK_NAME = "backtest_runs_period_check"
THREE_PERIOD_CHECK = "period IN ('training', 'validation', 'test')"
TWO_PERIOD_CHECK = "period IN ('in_sample', 'out_of_sample')"


def upgrade() -> None:
    # 1. The validation period on the version (R-19).
    op.add_column("strategy_versions", sa.Column("validation_start", sa.Date(), nullable=True))
    op.add_column("strategy_versions", sa.Column("validation_end", sa.Date(), nullable=True))
    op.create_check_constraint(
        "strategy_versions_validation_ordered_check",
        "strategy_versions",
        "validation_start IS NULL OR validation_end > validation_start",
    )
    op.create_check_constraint(
        "strategy_versions_validation_after_training_check",
        "strategy_versions",
        "validation_start IS NULL OR training_end IS NULL OR validation_start > training_end",
    )

    # 2. The period domain widens from two values to three.
    op.drop_constraint(PERIOD_CHECK_NAME, "backtest_runs", type_="check")
    op.create_check_constraint(PERIOD_CHECK_NAME, "backtest_runs", THREE_PERIOD_CHECK)

    # 3. The search tables. The run is created without the foreign key to the
    #    trials, because the two reference each other (S-7.12).
    op.create_table(
        "hyperparameter_search_runs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("strategy_version_id", sa.BigInteger(), nullable=False),
        sa.Column("job_id", sa.BigInteger(), nullable=True),
        sa.Column("learner_key", sa.Text(), nullable=False),
        sa.Column("search_key", sa.Text(), nullable=False),
        sa.Column("objective_key", sa.Text(), nullable=False),
        sa.Column("training_start", sa.Date(), nullable=False),
        sa.Column("training_end", sa.Date(), nullable=False),
        sa.Column("validation_start", sa.Date(), nullable=False),
        sa.Column("validation_end", sa.Date(), nullable=False),
        sa.Column("repeat_count", sa.Integer(), nullable=False),
        sa.Column("candidate_count", sa.Integer(), nullable=False),
        sa.Column("abandoned_early", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("standard_error_multiple", sa.Float(), nullable=False),
        sa.Column("recommended_trial_id", sa.BigInteger(), nullable=True),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "repeat_count >= 1", name="hyperparameter_search_runs_repeat_count_positive_check"
        ),
        sa.CheckConstraint(
            "candidate_count >= 1", name="hyperparameter_search_runs_candidate_count_positive_check"
        ),
        sa.CheckConstraint(
            "validation_end > validation_start",
            name="hyperparameter_search_runs_validation_ordered_check",
        ),
        sa.CheckConstraint(
            "validation_start > training_end",
            name="hyperparameter_search_runs_validation_after_training_check",
        ),
        sa.ForeignKeyConstraint(
            ["strategy_version_id"],
            ["strategy_versions.id"],
            name="hyperparameter_search_runs_strategy_version_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["jobs.id"],
            name="hyperparameter_search_runs_job_id_fkey",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="hyperparameter_search_runs_pkey"),
    )
    op.create_index(
        "hp_search_runs_version_idx",
        "hyperparameter_search_runs",
        ["strategy_version_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "hyperparameter_search_runs_job_id_idx", "hyperparameter_search_runs", ["job_id"]
    )

    op.create_table(
        "hyperparameter_search_trials",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("search_run_id", sa.BigInteger(), nullable=False),
        sa.Column("hyperparameters", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("objective_values", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("objective_mean", sa.Float(), nullable=True),
        sa.Column("objective_standard_error", sa.Float(), nullable=True),
        sa.Column("epochs_used", sa.Integer(), nullable=True),
        sa.Column("is_within_band", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_recommended", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("rank", sa.Integer(), nullable=True),
        sa.Column("fit_seconds", sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "objective_standard_error IS NULL OR objective_standard_error >= 0",
            name="hyperparameter_search_trials_standard_error_non_negative_check",
        ),
        sa.CheckConstraint(
            "(objective_mean IS NULL) = (rank IS NULL)",
            name="hyperparameter_search_trials_rank_matches_mean_check",
        ),
        sa.ForeignKeyConstraint(
            ["search_run_id"],
            ["hyperparameter_search_runs.id"],
            name="hyperparameter_search_trials_search_run_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="hyperparameter_search_trials_pkey"),
    )
    op.create_index(
        "hp_trials_combination_idx",
        "hyperparameter_search_trials",
        ["search_run_id", "hyperparameters"],
        unique=True,
    )
    op.create_index(
        "hp_trials_recommended_idx",
        "hyperparameter_search_trials",
        ["search_run_id"],
        unique=True,
        postgresql_where=sa.text("is_recommended"),
    )
    op.create_index(
        "hp_trials_run_rank_idx", "hyperparameter_search_trials", ["search_run_id", "rank"]
    )
    op.create_foreign_key(
        "hyperparameter_search_runs_recommended_trial_id_fkey",
        "hyperparameter_search_runs",
        "hyperparameter_search_trials",
        ["recommended_trial_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "hyperparameter_search_runs_recommended_trial_id_idx",
        "hyperparameter_search_runs",
        ["recommended_trial_id"],
    )
    op.execute(TRIGGER)

    # 4. How a trained model records what was searched and what was confirmed
    #    (R-21). The two new text columns are NOT NULL; the server default
    #    exists only to fill the rows an installed database might already hold
    #    and is dropped immediately, so the application must always state them.
    op.add_column("trained_models", sa.Column("search_run_id", sa.BigInteger(), nullable=True))
    op.add_column("trained_models", sa.Column("selected_trial_id", sa.BigInteger(), nullable=True))
    op.add_column(
        "trained_models",
        sa.Column("selection_mode", sa.Text(), nullable=False, server_default="manual"),
    )
    op.add_column(
        "trained_models",
        sa.Column(
            "fitted_on", sa.Text(), nullable=False, server_default=FITTED_ON_TRAINING_AND_VALIDATION
        ),
    )
    op.alter_column("trained_models", "selection_mode", server_default=None)
    op.alter_column("trained_models", "fitted_on", server_default=None)
    op.create_check_constraint(
        "trained_models_selection_mode_check",
        "trained_models",
        "selection_mode IN ('recommended', 'user_override', 'manual')",
    )
    op.create_check_constraint(
        "trained_models_fitted_on_check",
        "trained_models",
        "fitted_on IN ('training', 'training_and_validation')",
    )
    op.create_foreign_key(
        "trained_models_search_run_id_fkey",
        "trained_models",
        "hyperparameter_search_runs",
        ["search_run_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "trained_models_selected_trial_id_fkey",
        "trained_models",
        "hyperparameter_search_trials",
        ["selected_trial_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("trained_models_search_run_id_idx", "trained_models", ["search_run_id"])
    op.create_index("trained_models_selected_trial_id_idx", "trained_models", ["selected_trial_id"])


def downgrade() -> None:
    op.drop_index("trained_models_selected_trial_id_idx", table_name="trained_models")
    op.drop_index("trained_models_search_run_id_idx", table_name="trained_models")
    op.drop_constraint("trained_models_selected_trial_id_fkey", "trained_models", type_="foreignkey")
    op.drop_constraint("trained_models_search_run_id_fkey", "trained_models", type_="foreignkey")
    op.drop_constraint("trained_models_fitted_on_check", "trained_models", type_="check")
    op.drop_constraint("trained_models_selection_mode_check", "trained_models", type_="check")
    op.drop_column("trained_models", "fitted_on")
    op.drop_column("trained_models", "selection_mode")
    op.drop_column("trained_models", "selected_trial_id")
    op.drop_column("trained_models", "search_run_id")

    op.drop_constraint(
        "hyperparameter_search_runs_recommended_trial_id_fkey",
        "hyperparameter_search_runs",
        type_="foreignkey",
    )
    op.drop_table("hyperparameter_search_trials")
    op.drop_table("hyperparameter_search_runs")

    # The two-value domain cannot represent a validation row, so the downgrade
    # deletes those rows rather than merging them into 'in_sample', which would
    # violate the (run_group_id, period) unique constraint.
    op.execute("DELETE FROM backtest_runs WHERE period = 'validation'")
    op.execute("UPDATE backtest_runs SET period = 'in_sample' WHERE period = 'training'")
    op.execute("UPDATE backtest_runs SET period = 'out_of_sample' WHERE period = 'test'")
    op.drop_constraint(PERIOD_CHECK_NAME, "backtest_runs", type_="check")
    op.create_check_constraint(PERIOD_CHECK_NAME, "backtest_runs", TWO_PERIOD_CHECK)

    op.drop_constraint(
        "strategy_versions_validation_after_training_check", "strategy_versions", type_="check"
    )
    op.drop_constraint(
        "strategy_versions_validation_ordered_check", "strategy_versions", type_="check"
    )
    op.drop_column("strategy_versions", "validation_end")
    op.drop_column("strategy_versions", "validation_start")
