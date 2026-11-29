"""Several runs on one date axis (S-8.6, R-14).

The runs are aligned here rather than in the router: every series is as long
as `aligned_dates`, with a run's last known value carried forward and nulls
before its first point, so a chart can plot curves of different lengths
without the client reimplementing the join (AC-cmp-1).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.equity_point_row import EquityPointRow
from app.models.api.run_summary_response import RunSummaryResponse


class RunComparisonResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    runs: list[RunSummaryResponse]
    aligned_dates: list[date]
    series: dict[str, list[float | None]]

    @classmethod
    def from_runs(
        cls,
        runs: Sequence[BacktestRunRow],
        curves: Mapping[int, Sequence[EquityPointRow]],
    ) -> RunComparisonResponse:
        aligned = sorted({point.trade_date for points in curves.values() for point in points})
        return cls(
            runs=[RunSummaryResponse.from_row(row) for row in runs],
            aligned_dates=aligned,
            series={
                str(run_id): cls._aligned_values(aligned, curves.get(run_id, ()))
                for run_id in (row.id or 0 for row in runs)
            },
        )

    @staticmethod
    def _aligned_values(
        aligned: Sequence[date], points: Sequence[EquityPointRow]
    ) -> list[float | None]:
        by_date = {point.trade_date: float(point.portfolio_value) for point in points}
        values: list[float | None] = []
        carried: float | None = None
        for trade_date in aligned:
            carried = by_date.get(trade_date, carried)
            values.append(carried)
        return values
