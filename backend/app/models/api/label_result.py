"""What a label builder produced (S-6.7). A dataclass rather than a Pydantic
model because it carries a pandas Series."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True)
class LabelResult:
    labels: pd.Series
    buy_threshold: float
    sell_threshold: float
    dropped_rows: int
