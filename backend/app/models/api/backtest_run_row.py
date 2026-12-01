"""The non-metric half of a backtest_runs row: everything the orchestrator
knows before the period is run, plus the identifiers a reader needs
afterwards (S-7.7)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any


@dataclass(frozen=True, slots=True)
class BacktestRunRow:
    run_group_id: uuid.UUID
    strategy_version_id: int
    period: str
    start_date: date
    end_date: date
    starting_capital: Decimal
    exchange_id: int
    timeframe: str
    cost_model_key: str
    cost_model_config: dict[str, Any]
    impact_model_key: str
    position_sizer_key: str
    benchmark_policy_key: str
    seed: int
    trained_model_id: int | None = None
    job_id: int | None = None
    id: int | None = None
    created_at: datetime | None = None
    # The rest of what the run was frozen with, as the jsonb column stores it
    # (S-25.2 G-7). A dict rather than the typed model, because this record is
    # what the repository writes and reads row-shaped.
    simulation_config: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    benchmark_metrics: dict[str, float] = field(default_factory=dict)
    trade_count: int = 0
    # Read from the join every query of a run row makes, so the Runs list and
    # the run header print names rather than ids (S-25.2 G-3). Unset on a row
    # a caller is building to persist, which names its version and nothing
    # else.
    strategy_id: int | None = None
    strategy_name: str | None = None
    strategy_kind: str | None = None
    version_number: int | None = None
    symbol: str | None = None
    total_cost: Decimal = Decimal("0")
