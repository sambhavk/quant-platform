"""One measurement over a MetricContext.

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
    def description(self) -> str:
        """The definition this metric was computed under, in one sentence or
        two: the catalog serves it, so a reader of the comparison table never
        has to guess what a name means."""

    @property
    @abstractmethod
    def unit(self) -> str:
        """How the value is to be read, from app/constants/metrics.py."""

    @property
    @abstractmethod
    def higher_is_better(self) -> bool:
        """Which direction the comparison table sorts and highlights."""

    def can_compute(self, _context: MetricContext) -> bool:
        """Whether this metric is measurable on the given context. A metric
        that is not is left out of the reported block entirely, so it reads as
        absent rather than as a meaningless zero."""
        return True

    @abstractmethod
    def compute(self, context: MetricContext) -> float: ...
