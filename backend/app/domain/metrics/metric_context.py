"""Everything a metric calculator may read, built once per measured run.

activity is optional because not every measured series has one: the
benchmark curve is simulated for comparison and carries no activity, so the
metrics derived from activity are absent for it rather than zero.

trading_days_per_year comes from the resolved ExchangeAdapter rather than a
constant, so a venue with a different session count annualizes correctly and
no calculator names 252.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.domain.simulation.simulation_activity import SimulationActivity


@dataclass(frozen=True, slots=True)
class MetricContext:
    portfolio_value: pd.Series
    daily_returns: pd.Series
    trade_count: int
    trading_days_per_year: int
    risk_free_rate: float
    activity: SimulationActivity | None = None
