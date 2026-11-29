"""trained models, backtest runs, equity points and trades

Revision ID: 0004_models_and_runs
Revises: 0003_strategies
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.constants.market import TIMEFRAME_DAILY

revision: str = "0004_models_and_runs"
down_revision: str | None = "0003_strategies"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TRIGGER_TEMPLATE = """
CREATE TRIGGER {table}_set_updated_at
BEFORE UPDATE ON {table}
FOR EACH ROW EXECUTE FUNCTION set_updated_at();
"""
TRIGGERED_TABLES = ("trained_models", "backtest_runs", "backtest_trades")


def _metric_columns(prefix: str = "") -> list[sa.Column[float]]:
    names = (
        "cumulative_return",
        "average_daily_return",
        "std_daily_return",
        "sharpe_ratio",
        "maximum_drawdown",
    )
    return [sa.Column(f"{prefix}{name}", sa.Float(), nullable=False) for name in names]


def upgrade() -> None:
    op.create_table(
        "trained_models",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("strategy_version_id", sa.BigInteger(), nullable=False),
        sa.Column("job_id", sa.BigInteger(), nullable=True),
        sa.Column("learner_key", sa.Text(), nullable=False),
        sa.Column("artifact_path", sa.Text(), nullable=False),
        sa.Column("artifact_sha256", sa.String(length=64), nullable=False),
        sa.Column("artifact_format_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("feature_columns", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("buy_threshold", sa.Float(), nullable=True),
        sa.Column("sell_threshold", sa.Float(), nullable=True),
        sa.Column("trained_rows", sa.Integer(), nullable=False),
        sa.Column("hyperparameters", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("training_seconds", sa.Numeric(precision=10, scale=3), nullable=False),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("trained_rows > 0", name="trained_models_trained_rows_positive_check"),
        sa.ForeignKeyConstraint(
            ["strategy_version_id"],
            ["strategy_versions.id"],
            name="trained_models_strategy_version_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name="trained_models_job_id_fkey", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="trained_models_pkey"),
        sa.UniqueConstraint(
            "artifact_sha256",
            "strategy_version_id",
            name="trained_models_artifact_sha256_strategy_version_id_key",
        ),
    )
    op.create_index(
        "trained_models_active_version_idx",
        "trained_models",
        ["strategy_version_id"],
        unique=True,
        postgresql_where=sa.text("superseded_at IS NULL"),
    )
    op.create_index(
        "trained_models_strategy_version_id_idx", "trained_models", ["strategy_version_id"]
    )
    op.create_index("trained_models_job_id_idx", "trained_models", ["job_id"])

    op.create_table(
        "backtest_runs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("run_group_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("strategy_version_id", sa.BigInteger(), nullable=False),
        sa.Column("trained_model_id", sa.BigInteger(), nullable=True),
        sa.Column("job_id", sa.BigInteger(), nullable=True),
        sa.Column("period", sa.Text(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("starting_capital", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("exchange_id", sa.BigInteger(), nullable=False),
        sa.Column("timeframe", sa.Text(), server_default=TIMEFRAME_DAILY, nullable=False),
        sa.Column("cost_model_key", sa.Text(), nullable=False),
        sa.Column("cost_model_config", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("impact_model_key", sa.Text(), nullable=False),
        sa.Column("position_sizer_key", sa.Text(), nullable=False),
        sa.Column("benchmark_policy_key", sa.Text(), nullable=False),
        sa.Column("metrics", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        *_metric_columns(),
        sa.Column("final_value", sa.Float(), nullable=False),
        sa.Column("benchmark_metrics", sa.dialects.postgresql.JSONB(), nullable=False),
        *_metric_columns("benchmark_"),
        sa.Column("trade_count", sa.Integer(), nullable=False),
        sa.Column("total_cost", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "period IN ('in_sample', 'out_of_sample')", name="backtest_runs_period_check"
        ),
        sa.CheckConstraint("end_date > start_date", name="backtest_runs_dates_ordered_check"),
        sa.CheckConstraint(
            "starting_capital > 0", name="backtest_runs_starting_capital_positive_check"
        ),
        sa.CheckConstraint("trade_count >= 0", name="backtest_runs_trade_count_non_negative_check"),
        sa.ForeignKeyConstraint(
            ["strategy_version_id"],
            ["strategy_versions.id"],
            name="backtest_runs_strategy_version_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["trained_model_id"],
            ["trained_models.id"],
            name="backtest_runs_trained_model_id_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name="backtest_runs_job_id_fkey", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["exchange_id"],
            ["exchanges.id"],
            name="backtest_runs_exchange_id_fkey",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="backtest_runs_pkey"),
        sa.UniqueConstraint("run_group_id", "period", name="backtest_runs_run_group_id_period_key"),
    )
    op.create_index(
        "backtest_runs_version_created_idx",
        "backtest_runs",
        ["strategy_version_id", sa.text("created_at DESC")],
    )
    op.create_index("backtest_runs_sharpe_idx", "backtest_runs", [sa.text("sharpe_ratio DESC")])
    op.create_index("backtest_runs_trained_model_id_idx", "backtest_runs", ["trained_model_id"])
    op.create_index("backtest_runs_job_id_idx", "backtest_runs", ["job_id"])
    op.create_index("backtest_runs_exchange_id_idx", "backtest_runs", ["exchange_id"])

    op.create_table(
        "backtest_equity_points",
        sa.Column("backtest_run_id", sa.BigInteger(), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("portfolio_value", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("benchmark_value", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("cash", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("drawdown", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(
            ["backtest_run_id"],
            ["backtest_runs.id"],
            name="backtest_equity_points_backtest_run_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "backtest_run_id", "trade_date", name="backtest_equity_points_pkey"
        ),
    )

    op.create_table(
        "backtest_trades",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("backtest_run_id", sa.BigInteger(), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("symbol_id", sa.BigInteger(), nullable=False),
        sa.Column("side", sa.Text(), nullable=False),
        sa.Column("shares", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("cost_total", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("cost_breakdown", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("cash_after", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("position_after", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("side IN ('buy', 'sell')", name="backtest_trades_side_check"),
        sa.CheckConstraint("shares > 0", name="backtest_trades_shares_positive_check"),
        sa.CheckConstraint("price > 0", name="backtest_trades_price_positive_check"),
        sa.CheckConstraint("cost_total >= 0", name="backtest_trades_cost_total_non_negative_check"),
        sa.ForeignKeyConstraint(
            ["backtest_run_id"],
            ["backtest_runs.id"],
            name="backtest_trades_backtest_run_id_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["symbol_id"], ["symbols.id"], name="backtest_trades_symbol_id_fkey", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="backtest_trades_pkey"),
    )
    op.create_index(
        "backtest_trades_run_date_idx", "backtest_trades", ["backtest_run_id", "trade_date"]
    )
    op.create_index("backtest_trades_symbol_id_idx", "backtest_trades", ["symbol_id"])

    for table in TRIGGERED_TABLES:
        op.execute(TRIGGER_TEMPLATE.format(table=table))


def downgrade() -> None:
    op.drop_table("backtest_trades")
    op.drop_table("backtest_equity_points")
    op.drop_table("backtest_runs")
    op.drop_table("trained_models")
