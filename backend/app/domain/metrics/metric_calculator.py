"""One measurement over a MetricContext (S-6.14, S-24.13).

A new metric is one implementation of this class plus one registration line:
MetricsService runs whatever the registry holds and never names a metric.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.metrics.metric_context import MetricContext


class MetricCalculator(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @property
    @abstractmethod
    def label(self) -> str: ...

    @property
    @abstractmethod
    def higher_is_better(self) -> bool:
        """Which direction the comparison table sorts and highlights."""

    @abstractmethod
    def compute(self, context: MetricContext) -> float: ...
