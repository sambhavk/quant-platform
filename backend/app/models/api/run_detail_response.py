"""One backtest run in full.

`resolved_parameters` travels with the run because a run is read long after
its version may have been superseded, and what it was run with is part of what
it means. `simulation_config` is the rest of that answer: the
round lot, execution delay, impact parameters, benchmark, indicator
configurations and artifact digest the run was frozen with. It
is typed rather than a loose document, so the shape is in the OpenAPI schema
the frontend is generated against, and it is null for a run written before the
column existed.

`bar_quality` is not stored on the run at all: it is counted from the bars the
window covers at read time. A run already written cannot be given a figure it
never recorded, and no figure is invented for it - what the stored bars say
now is the honest answer, and null when the window holds no bars.
"""

from __future__ import annotations

from typing import Any

from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.bar_quality_response import BarQualityResponse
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
    # How much of the run's window is real price history rather than carried.
    # Null when nothing is stored for the window, which is not
    # the same statement as none of it being carried.
    bar_quality: BarQualityResponse | None = None

    @classmethod
    def from_row(
        cls,
        row: BacktestRunRow,
        resolved_parameters: dict[str, Any] | None = None,
        bar_quality: BarQualityResponse | None = None,
    ) -> RunDetailResponse:
        return cls(
            bar_quality=bar_quality,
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
