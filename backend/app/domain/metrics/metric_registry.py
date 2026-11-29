"""MetricRegistry (S-24.13). A key is only ever a dictionary lookup, so an
unknown metric is a handled error rather than an import failure."""

from __future__ import annotations

from app.domain.metrics.metric_calculator import MetricCalculator
from app.exceptions.unknown_metric_error import UnknownMetricError


class MetricRegistry:
    def __init__(self) -> None:
        self._calculators: dict[str, MetricCalculator] = {}

    def register(self, calculator: MetricCalculator) -> None:
        self._calculators[calculator.key] = calculator

    def get(self, key: str) -> MetricCalculator:
        try:
            return self._calculators[key]
        except KeyError:
            raise UnknownMetricError(details={"metric_key": key}) from None

    def all(self) -> tuple[MetricCalculator, ...]:
        return tuple(self._calculators.values())


METRIC_REGISTRY = MetricRegistry()
