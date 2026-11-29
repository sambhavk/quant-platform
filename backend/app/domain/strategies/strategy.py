"""What every strategy kind must do (S-6.9): turn an indicator frame into a
target position per bar. Nothing downstream knows which kind it holds."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import pandas as pd


@runtime_checkable
class Strategy(Protocol):
    def target_positions(self, indicator_frame: pd.DataFrame, prices: pd.Series) -> pd.Series:
        """Values in {-1, 0, +1} on the frame's index."""
