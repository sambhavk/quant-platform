"""A symbol's stored bars as the API returns them (S-8.2).

Columnar rather than row-oriented, because every consumer is a chart.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
from pydantic import BaseModel, ConfigDict


class BarSeriesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str
    dates: list[date]
    columns: dict[str, list[float]]

    @classmethod
    def from_frame(cls, symbol: str, frame: pd.DataFrame) -> BarSeriesResponse:
        return cls(
            symbol=symbol,
            dates=[timestamp.date() for timestamp in pd.DatetimeIndex(frame.index)],
            columns={
                str(name): [float(value) for value in frame[name].to_numpy()]
                for name in frame.columns
            },
        )
