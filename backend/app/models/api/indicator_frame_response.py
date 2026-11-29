"""A computed indicator frame as the preview endpoint returns it (S-8.3)."""

from __future__ import annotations

from datetime import date

import pandas as pd
from pydantic import BaseModel, ConfigDict


class IndicatorFrameResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dates: list[date]
    columns: dict[str, list[float]]

    @classmethod
    def from_frame(cls, frame: pd.DataFrame) -> IndicatorFrameResponse:
        return cls(
            dates=[timestamp.date() for timestamp in pd.DatetimeIndex(frame.index)],
            columns={
                str(name): [float(value) for value in frame[name].to_numpy()]
                for name in frame.columns
            },
        )
