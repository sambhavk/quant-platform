"""backtest_runs (S-7.7): one row per (run group, period). The six R-11
metrics are promoted to columns so they can be sorted and indexed; they are
projections of the metrics document written in the same transaction."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.market import ORDERED_PERIODS, TIMEFRAME_DAILY
from app.models.orm.base import Base, IdentityMixin, TimestampMixin

CAPITAL_PRECISION = 18
CAPITAL_SCALE = 2
COST_PRECISION = 18
COST_SCALE = 4
_PERIOD_LIST = ", ".join(f"'{period}'" for period in ORDERED_PERIODS)


def _metric_column() -> Mapped[float]:
    return mapped_column(Float, nullable=False)


class BacktestRun(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "backtest_runs"
    __table_args__ = (
        CheckConstraint(f"period IN ({_PERIOD_LIST})", name="period"),
        CheckConstraint("end_date > start_date", name="dates_ordered"),
        CheckConstraint("starting_capital > 0", name="starting_capital_positive"),
        CheckConstraint("trade_count >= 0", name="trade_count_non_negative"),
        UniqueConstraint("run_group_id", "period", name="backtest_runs_run_group_id_period_key"),
        Index("backtest_runs_version_created_idx", "strategy_version_id", text("created_at DESC")),
        Index("backtest_runs_sharpe_idx", text("sharpe_ratio DESC")),
        Index("backtest_runs_trained_model_id_idx", "trained_model_id"),
        Index("backtest_runs_job_id_idx", "job_id"),
        Index("backtest_runs_exchange_id_idx", "exchange_id"),
    )

    run_group_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    strategy_version_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("strategy_versions.id", ondelete="CASCADE"), nullable=False
    )
    trained_model_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("trained_models.id", ondelete="RESTRICT"), nullable=True
    )
    job_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    period: Mapped[str] = mapped_column(Text, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    starting_capital: Mapped[Decimal] = mapped_column(
        Numeric(CAPITAL_PRECISION, CAPITAL_SCALE), nullable=False
    )
    exchange_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("exchanges.id", ondelete="RESTRICT"), nullable=False
    )
    timeframe: Mapped[str] = mapped_column(Text, nullable=False, server_default=TIMEFRAME_DAILY)
    cost_model_key: Mapped[str] = mapped_column(Text, nullable=False)
    cost_model_config: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    impact_model_key: Mapped[str] = mapped_column(Text, nullable=False)
    position_sizer_key: Mapped[str] = mapped_column(Text, nullable=False)
    benchmark_policy_key: Mapped[str] = mapped_column(Text, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    # Everything else the run was frozen with: round lot, execution delay,
    # impact parameters, benchmark symbol, the indicator configurations it
    # pinned and the artifact digest it loaded. One document because they are
    # only ever displayed together (S-25.2 G-7).
    simulation_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    seed: Mapped[int] = mapped_column(Integer, nullable=False)

    cumulative_return: Mapped[float] = _metric_column()
    average_daily_return: Mapped[float] = _metric_column()
    std_daily_return: Mapped[float] = _metric_column()
    sharpe_ratio: Mapped[float] = _metric_column()
    maximum_drawdown: Mapped[float] = _metric_column()
    final_value: Mapped[float] = _metric_column()

    benchmark_metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    benchmark_cumulative_return: Mapped[float] = _metric_column()
    benchmark_average_daily_return: Mapped[float] = _metric_column()
    benchmark_std_daily_return: Mapped[float] = _metric_column()
    benchmark_sharpe_ratio: Mapped[float] = _metric_column()
    benchmark_maximum_drawdown: Mapped[float] = _metric_column()

    trade_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(COST_PRECISION, COST_SCALE), nullable=False)
