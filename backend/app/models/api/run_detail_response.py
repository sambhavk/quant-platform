"""One backtest run in full (S-8.6).

`resolved_parameters` travels with the run because a run is read long after
its version may have been superseded, and what it was run with is part of what
it means (R-9, AC-ver-2).
"""

from __future__ import annotations

from typing import Any

from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.run_summary_response import RunSummaryResponse


class RunDetailResponse(RunSummaryResponse):
    timeframe: str
    impact_model_key: str
    position_sizer_key: str
    benchmark_policy_key: str
    cost_model_config: dict[str, Any] = {}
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
            resolved_parameters=resolved_parameters or {},
        )
