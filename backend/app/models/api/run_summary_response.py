"""One backtest run as the list endpoint returns it.

`benchmark_symbol` is read out of the run's frozen `simulation_config` the way
the detail response reads it, because a summary is enough to draw a benchmark
curve and the curve has to be labelled with what it was actually computed on:
a run can trade one share and be benchmarked on an index. Only the symbol is
lifted, not the whole frozen document - the rest of it is read on the detail
screen, and a list of runs would carry it on every row for nothing. It is
null, never the traded symbol, for a run written before the config was kept:
a guess here is the mislabelling this field exists to end.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.frozen_simulation_config import FrozenSimulationConfig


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
    benchmark_symbol: str | None = None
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
            "benchmark_symbol": cls.benchmark_symbol_of(row),
            "trained_model_id": row.trained_model_id,
            "job_id": row.job_id,
            "created_at": row.created_at,
        }

    @staticmethod
    def benchmark_symbol_of(row: BacktestRunRow) -> str | None:
        if not row.simulation_config:
            return None
        return FrozenSimulationConfig.model_validate(row.simulation_config).benchmark_symbol
