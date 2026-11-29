"""The metric block of one measured run (S-6.14).

values carries every registered metric, so registering a calculator adds a
field to the reported block with no edit here. The named fields are typed
accessors over values rather than stored attributes, which is what keeps the
dataclass closed to modification (S-24.13).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.constants.metrics import METRIC_KEY_TRADE_COUNT
from app.constants.simulation import (
    METRIC_KEY_AVERAGE_DAILY_RETURN,
    METRIC_KEY_CUMULATIVE_RETURN,
    METRIC_KEY_FINAL_VALUE,
    METRIC_KEY_MAXIMUM_DRAWDOWN,
    METRIC_KEY_SHARPE_RATIO,
    METRIC_KEY_STD_DAILY_RETURN,
)
from app.exceptions.unknown_metric_error import UnknownMetricError


@dataclass(frozen=True, slots=True)
class PerformanceMetrics:
    values: Mapping[str, float]

    @property
    def cumulative_return(self) -> float:
        return self.value_of(METRIC_KEY_CUMULATIVE_RETURN)

    @property
    def average_daily_return(self) -> float:
        return self.value_of(METRIC_KEY_AVERAGE_DAILY_RETURN)

    @property
    def std_daily_return(self) -> float:
        return self.value_of(METRIC_KEY_STD_DAILY_RETURN)

    @property
    def sharpe_ratio(self) -> float:
        return self.value_of(METRIC_KEY_SHARPE_RATIO)

    @property
    def maximum_drawdown(self) -> float:
        return self.value_of(METRIC_KEY_MAXIMUM_DRAWDOWN)

    @property
    def final_value(self) -> float:
        return self.value_of(METRIC_KEY_FINAL_VALUE)

    @property
    def trade_count(self) -> int:
        return int(self.value_of(METRIC_KEY_TRADE_COUNT))

    def value_of(self, metric_key: str) -> float:
        try:
            return self.values[metric_key]
        except KeyError:
            raise UnknownMetricError(details={"metric_key": metric_key}) from None
