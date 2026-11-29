"""What running one period produced (S-6.16).

The equity curve and the trade log travel as frames because that is what the
simulator produces and what the repository writes in bulk; the metrics travel
as PerformanceMetrics so a newly registered metric needs no change here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd

from app.domain.metrics.performance_metrics import PerformanceMetrics


@dataclass(frozen=True, slots=True)
class PeriodOutcome:
    period: str
    start_date: date
    end_date: date
    metrics: PerformanceMetrics
    benchmark_metrics: PerformanceMetrics
    equity: pd.DataFrame
    trades: pd.DataFrame
    trade_count: int
    total_cost: Decimal
