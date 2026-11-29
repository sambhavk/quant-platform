"""What one simulated period produced (S-6.13).

A dataclass rather than a Pydantic model because it carries pandas objects;
the router projects it onto response models at the API boundary.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pandas as pd


@dataclass(frozen=True, slots=True)
class SimulationResult:
    portfolio_value: pd.Series
    cash: pd.Series
    holdings: pd.DataFrame
    trade_log: pd.DataFrame
    total_cost: Decimal
    trade_count: int
