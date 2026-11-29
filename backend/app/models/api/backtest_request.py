"""What one backtest run was asked for (S-6.16).

Every key here is resolved through its own registry, so a run records which
implementation produced it and a new implementation is selectable without an
API change (R-18).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.constants.market import TIMEFRAME_DAILY
from app.constants.simulation import (
    DEFAULT_BENCHMARK_POLICY_KEY,
    DEFAULT_POSITION_SIZER_KEY,
)
from app.models.api.parameter_choice import ParameterChoice


class BacktestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy_version_id: int
    test_start: date
    test_end: date
    starting_capital: Decimal = Field(gt=0)
    cost_model_key: str
    seed: int
    include_training_period: bool = True
    include_validation_period: bool = True
    cost_model_overrides: dict[str, Any] = Field(default_factory=dict)
    position_sizer_key: str = DEFAULT_POSITION_SIZER_KEY
    position_sizer_parameters: dict[str, ParameterChoice] = Field(default_factory=dict)
    benchmark_policy_key: str = DEFAULT_BENCHMARK_POLICY_KEY
    timeframe: str = TIMEFRAME_DAILY
