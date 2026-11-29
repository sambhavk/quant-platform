"""The mirror of CrossesAboveOperator: true only on the bar the series moves
through the threshold from above (S-6.9)."""

from __future__ import annotations

import pandas as pd

from app.constants.strategies import OPERATOR_KEY_CROSSES_BELOW, PREVIOUS_BAR_SHIFT
from app.domain.strategies.condition_operator import ConditionOperator


class CrossesBelowOperator(ConditionOperator):
    @property
    def key(self) -> str:
        return OPERATOR_KEY_CROSSES_BELOW

    @property
    def label(self) -> str:
        return "crosses below"

    def apply(self, series: pd.Series, threshold: float) -> pd.Series:
        previous = series.shift(PREVIOUS_BAR_SHIFT)
        return (series < threshold) & (previous >= threshold)
