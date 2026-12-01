"""What one backtest run was asked for (S-6.16, S-25.2 G-4).

Every key here is resolved through its own registry, so a run records which
implementation produced it and a new implementation is selectable without an
API change (R-18).

Two shapes, because the two Build screens ask two different questions. A
manual version has no stored periods, so it is run over a plain date range.
An ML version is run over the periods it was fitted and selected on, named
rather than dated, so a run cannot quietly evaluate a window the split never
assigned. The range stays on the request for the test period alone, which
belongs to the run and not to the version (see `period_set.py`). Which of the
two a given version takes is decided by `RunWindowResolver`, because only the
strategy kind knows.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.constants.market import ORDERED_PERIODS, TIMEFRAME_DAILY
from app.constants.simulation import (
    DEFAULT_BENCHMARK_POLICY_KEY,
    DEFAULT_POSITION_SIZER_KEY,
)
from app.models.api.parameter_choice import ParameterChoice

UNKNOWN_PERIOD_MESSAGE = f"Each period must be one of {', '.join(ORDERED_PERIODS)}."
REPEATED_PERIOD_MESSAGE = "A period named twice would run the same window twice."
HALF_RANGE_MESSAGE = "A date range needs both of start_date and end_date."


class BacktestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy_version_id: int
    starting_capital: Decimal = Field(gt=0)
    cost_model_key: str
    seed: int
    start_date: date | None = None
    end_date: date | None = None
    periods: list[str] | None = Field(default=None, min_length=1)
    cost_model_overrides: dict[str, Any] = Field(default_factory=dict)
    position_sizer_key: str = DEFAULT_POSITION_SIZER_KEY
    position_sizer_parameters: dict[str, ParameterChoice] = Field(default_factory=dict)
    benchmark_policy_key: str = DEFAULT_BENCHMARK_POLICY_KEY
    timeframe: str = TIMEFRAME_DAILY

    @model_validator(mode="after")
    def reject_half_a_range(self) -> BacktestRequest:
        """One bound without the other is a form half filled in, not a window:
        refusing it here keeps every later reader able to treat the pair as
        present or absent together."""
        if (self.start_date is None) != (self.end_date is None):
            raise ValueError(HALF_RANGE_MESSAGE)
        return self

    @model_validator(mode="after")
    def reject_unusable_period_list(self) -> BacktestRequest:
        """Names and repeats are checked here because they are wrong whatever
        the strategy kind turns out to be; whether periods apply at all is the
        resolver's call."""
        if self.periods is None:
            return self
        unknown = [period for period in self.periods if period not in ORDERED_PERIODS]
        if unknown:
            raise ValueError(UNKNOWN_PERIOD_MESSAGE)
        if len(set(self.periods)) != len(self.periods):
            raise ValueError(REPEATED_PERIOD_MESSAGE)
        return self
