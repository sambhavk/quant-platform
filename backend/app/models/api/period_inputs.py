"""The two frames one period's run reads, built once (S-6.16, S-6.22.3).

A hyperparameter search runs the same period for every trial, so the indicator
frame and the price series are prepared once and handed to each run: the
per-trial cost is then a fit plus a simulation, never a re-derivation of
features.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd


@dataclass(frozen=True, slots=True)
class PeriodInputs:
    start_date: date
    end_date: date
    indicator_frame: pd.DataFrame
    prices: pd.Series

    @property
    def trading_dates(self) -> list[date]:
        return [timestamp.date() for timestamp in self.prices.index]
