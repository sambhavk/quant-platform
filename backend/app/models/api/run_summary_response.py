"""One backtest run as the list endpoint returns it (S-8.6)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.api.backtest_run_row import BacktestRunRow


class RunSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    run_group_id: str
    strategy_version_id: int
    period: str
    start_date: date
    end_date: date
    starting_capital: Decimal
    metrics: dict[str, float]
    benchmark_metrics: dict[str, float]
    trade_count: int
    total_cost: Decimal
    cost_model_key: str
    seed: int
    strategy_id: int | None = None
    strategy_name: str | None = None
    strategy_kind: str | None = None
    version_number: int | None = None
    symbol: str | None = None
    trained_model_id: int | None = None
    job_id: int | None = None
    created_at: datetime | None = None

    @classmethod
    def from_row(cls, row: BacktestRunRow) -> RunSummaryResponse:
        return cls(**cls.shared_fields(row))

    @classmethod
    def shared_fields(cls, row: BacktestRunRow) -> dict[str, Any]:
        return {
            "id": row.id or 0,
            "run_group_id": str(row.run_group_id),
            "strategy_version_id": row.strategy_version_id,
            "period": row.period,
            "start_date": row.start_date,
            "end_date": row.end_date,
            "starting_capital": row.starting_capital,
            "metrics": row.metrics,
            "benchmark_metrics": row.benchmark_metrics,
            "trade_count": row.trade_count,
            "total_cost": row.total_cost,
            "cost_model_key": row.cost_model_key,
            "seed": row.seed,
            "strategy_id": row.strategy_id,
            "strategy_name": row.strategy_name,
            "strategy_kind": row.strategy_kind,
            "version_number": row.version_number,
            "symbol": row.symbol,
            "trained_model_id": row.trained_model_id,
            "job_id": row.job_id,
            "created_at": row.created_at,
        }
