"""A run's equity curve (S-8.6). Columnar, because every consumer is a chart."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.api.equity_point_row import EquityPointRow


class EquityCurveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dates: list[date]
    portfolio_value: list[float]
    benchmark_value: list[float]
    drawdown: list[float]

    @classmethod
    def from_points(cls, points: Sequence[EquityPointRow]) -> EquityCurveResponse:
        return cls(
            dates=[point.trade_date for point in points],
            portfolio_value=[float(point.portfolio_value) for point in points],
            benchmark_value=[float(point.benchmark_value) for point in points],
            drawdown=[point.drawdown for point in points],
        )
