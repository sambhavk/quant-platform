"""How often a closed position made money.

Net profit decides a winner, not gross: a trip whose price move is positive
but smaller than its charges did not make money, and reporting it as a win
would overstate the hit rate exactly where costs matter most.
"""

from __future__ import annotations

from decimal import Decimal

from app.constants.metrics import (
    METRIC_DESCRIPTION_HIT_RATE,
    METRIC_KEY_HIT_RATE,
    METRIC_LABEL_HIT_RATE,
    METRIC_UNIT_PERCENT,
)
from app.domain.metrics.activity_metric_calculator import ActivityMetricCalculator
from app.domain.simulation.simulation_activity import SimulationActivity

BREAK_EVEN = Decimal("0")


class HitRateCalculator(ActivityMetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_HIT_RATE

    @property
    def label(self) -> str:
        return METRIC_LABEL_HIT_RATE

    @property
    def description(self) -> str:
        return METRIC_DESCRIPTION_HIT_RATE

    @property
    def unit(self) -> str:
        return METRIC_UNIT_PERCENT

    @property
    def higher_is_better(self) -> bool:
        return True

    def is_measurable(self, activity: SimulationActivity) -> bool:
        """A run that closed nothing has no hit rate. Zero would read as
        "every trip lost", which is a different claim."""
        return len(activity.round_trips) > 0

    def compute_from_activity(self, activity: SimulationActivity) -> float:
        winners = sum(1 for trip in activity.round_trips if trip.net_profit > BREAK_EVEN)
        return winners / len(activity.round_trips)
