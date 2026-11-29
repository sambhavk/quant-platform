"""A crossing, not a level: true only on the bar the series moves through the
threshold from below (S-6.9).

The one-bar shift is taken inside the loaded frame, which includes the warmup,
so no leading null reaches the evaluation window.
"""

from __future__ import annotations

import pandas as pd

from app.constants.strategies import OPERATOR_KEY_CROSSES_ABOVE, PREVIOUS_BAR_SHIFT
from app.domain.strategies.condition_operator import ConditionOperator


class CrossesAboveOperator(ConditionOperator):
    @property
    def key(self) -> str:
        return OPERATOR_KEY_CROSSES_ABOVE

    @property
    def label(self) -> str:
        return "crosses above"

    def apply(self, series: pd.Series, threshold: float) -> pd.Series:
        previous = series.shift(PREVIOUS_BAR_SHIFT)
        return (series > threshold) & (previous <= threshold)
