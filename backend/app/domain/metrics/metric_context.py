"""Everything a metric calculator may read, built once per measured run
(S-6.14).

trading_days_per_year comes from the resolved ExchangeAdapter rather than a
constant, so a venue with a different session count annualizes correctly and
no calculator names 252.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True)
class MetricContext:
    portfolio_value: pd.Series
    daily_returns: pd.Series
    trade_count: int
    trading_days_per_year: int
    risk_free_rate: float
