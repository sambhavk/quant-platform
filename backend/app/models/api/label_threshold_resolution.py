"""What a quantile label rule resolves its thresholds to.

A dataclass rather than a Pydantic model because it carries the usable
forward-return series, and because it is the domain's own return type: the
preview response model in this package is the HTTP shape built from it.

Both the raw quantile values and the floored thresholds are kept, so a caller
can tell a bar the data set from a bar the round-trip cost floor set. That
distinction is invisible in the thresholds alone, and an asymmetric training
year makes it the whole story.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True)
class LabelThresholdResolution:
    forward_return: pd.Series
    dropped_rows: int
    cost_floor: float
    buy_quantile_value: float
    sell_quantile_value: float
    buy_threshold: float
    sell_threshold: float
    is_buy_cost_floored: bool
    is_sell_cost_floored: bool

    @property
    def rows_used(self) -> int:
        return len(self.forward_return)
