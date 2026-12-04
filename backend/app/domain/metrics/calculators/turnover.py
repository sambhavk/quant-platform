"""How much notional the run put through the market per unit of equity.

One definition, stated in the metric's own description so no reader has to
infer it: filled notional over the whole window divided by the window's mean
marked equity, not annualized, with both legs of a round trip counted.
"""

from __future__ import annotations

from decimal import Decimal

from app.constants.metrics import (
    METRIC_DESCRIPTION_TURNOVER,
    METRIC_KEY_TURNOVER,
    METRIC_LABEL_TURNOVER,
    METRIC_UNIT_MULTIPLE,
)
from app.domain.metrics.activity_metric_calculator import ActivityMetricCalculator
from app.domain.simulation.simulation_activity import SimulationActivity

NO_EQUITY = Decimal("0")


class TurnoverCalculator(ActivityMetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_TURNOVER

    @property
    def label(self) -> str:
        return METRIC_LABEL_TURNOVER

    @property
    def description(self) -> str:
        return METRIC_DESCRIPTION_TURNOVER

    @property
    def unit(self) -> str:
        return METRIC_UNIT_MULTIPLE

    @property
    def higher_is_better(self) -> bool:
        """Turnover is a cost, not an achievement: every unit of it paid
        charges and impact."""
        return False

    def is_measurable(self, activity: SimulationActivity) -> bool:
        return activity.average_equity > NO_EQUITY

    def compute_from_activity(self, activity: SimulationActivity) -> float:
        return float(activity.traded_notional / activity.average_equity)
