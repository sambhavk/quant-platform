"""What POST /api/market-data/plan accepts (S-25.2 G-2).

The plan is a preflight, not a fetch: it answers how far back the indicators
reach, how much of that span is already stored and whether a job is needed at
all, so the plot and both run forms can print their caption from one read and
skip the job when there is nothing to fetch.

The warmup depends on what will be drawn, which is why the body names either
the indicator configurations a plot is about to layer or the strategy version
a run is about to use. Naming both would be two different answers to one
question; naming neither is legal and plans the bare window with the warmup
floor, which is what an empty plot needs.

`timeframe` is the enum rather than a free string, so a value no timeframe
exists for is a 422 naming the field. A value that exists but has no
repository registered is the registry's own ERR_UNSUPPORTED_TIMEFRAME.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.market.timeframe import Timeframe

TWO_SUBJECTS_MESSAGE = "name indicator_config_ids or strategy_version_id, not both"


class BarFetchPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    symbol: str = Field(min_length=1)
    timeframe: Timeframe
    start_date: date
    end_date: date
    indicator_config_ids: list[int] | None = None
    strategy_version_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def reject_two_subjects(self) -> BarFetchPlanRequest:
        if self.indicator_config_ids is not None and self.strategy_version_id is not None:
            raise ValueError(TWO_SUBJECTS_MESSAGE)
        return self
