"""Strictly below a threshold (S-6.9)."""

from __future__ import annotations

import pandas as pd

from app.constants.strategies import OPERATOR_KEY_LESS_THAN
from app.domain.strategies.condition_operator import ConditionOperator


class LessThanOperator(ConditionOperator):
    @property
    def key(self) -> str:
        return OPERATOR_KEY_LESS_THAN

    @property
    def label(self) -> str:
        return "is less than"

    def apply(self, series: pd.Series, threshold: float) -> pd.Series:
        return series < threshold
