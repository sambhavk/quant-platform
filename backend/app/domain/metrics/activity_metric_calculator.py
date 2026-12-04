"""A metric derived from the run's activity aggregates.

Its own base class rather than a branch in MetricsService: the service asks
every calculator whether it can compute, and these are the ones that cannot
when the measured series carries no activity. That is the single seam through
which exposure, turnover and hit rate are absent on the benchmark, and it is
also why a run written before these metrics existed reads back without the
keys instead of with zeros.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import cast

from app.domain.metrics.metric_calculator import MetricCalculator
from app.domain.metrics.metric_context import MetricContext
from app.domain.simulation.simulation_activity import SimulationActivity


class ActivityMetricCalculator(MetricCalculator):
    def can_compute(self, context: MetricContext) -> bool:
        return context.activity is not None and self.is_measurable(context.activity)

    def compute(self, context: MetricContext) -> float:
        # can_compute is the service's precondition for this call, so the
        # activity is present by construction.
        return self.compute_from_activity(cast(SimulationActivity, context.activity))

    def is_measurable(self, _activity: SimulationActivity) -> bool:
        """Whether this metric has a meaningful denominator in the activity."""
        return True

    @abstractmethod
    def compute_from_activity(self, activity: SimulationActivity) -> float: ...
