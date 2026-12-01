"""One backtest run in full (S-8.6).

`resolved_parameters` travels with the run because a run is read long after
its version may have been superseded, and what it was run with is part of what
it means (R-9, AC-ver-2). `simulation_config` is the rest of that answer: the
round lot, execution delay, impact parameters, benchmark, indicator
configurations and artifact digest the run was frozen with (S-25.2 G-7). It
is typed rather than a loose document, so the shape is in the OpenAPI schema
the frontend is generated against, and it is null for a run written before the
column existed.
"""

from __future__ import annotations

from typing import Any

from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.frozen_simulation_config import FrozenSimulationConfig
from app.models.api.run_summary_response import RunSummaryResponse


class RunDetailResponse(RunSummaryResponse):
    timeframe: str
    impact_model_key: str
    position_sizer_key: str
    benchmark_policy_key: str
    cost_model_config: dict[str, Any] = {}
    simulation_config: FrozenSimulationConfig | None = None
    resolved_parameters: dict[str, Any] = {}

    @classmethod
    def from_row(
        cls, row: BacktestRunRow, resolved_parameters: dict[str, Any] | None = None
    ) -> RunDetailResponse:
        return cls(
            **cls.shared_fields(row),
            timeframe=row.timeframe,
            impact_model_key=row.impact_model_key,
            position_sizer_key=row.position_sizer_key,
            benchmark_policy_key=row.benchmark_policy_key,
            cost_model_config=row.cost_model_config,
            simulation_config=(
                FrozenSimulationConfig.model_validate(row.simulation_config)
                if row.simulation_config
                else None
            ),
            resolved_parameters=resolved_parameters or {},
        )
