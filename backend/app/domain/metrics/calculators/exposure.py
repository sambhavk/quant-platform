"""How much of the run was spent holding something.

Read from the simulator's own session counts rather than reconstructed from
the stored equity curve: `backtest_equity_points` carries no position column,
so the curve cannot tell a flat session from a held one that happened not to
move.
"""

from __future__ import annotations

from app.constants.metrics import (
    METRIC_DESCRIPTION_EXPOSURE,
    METRIC_KEY_EXPOSURE,
    METRIC_LABEL_EXPOSURE,
    METRIC_UNIT_PERCENT,
)
from app.domain.metrics.activity_metric_calculator import ActivityMetricCalculator
from app.domain.simulation.simulation_activity import SimulationActivity


class ExposureCalculator(ActivityMetricCalculator):
    @property
    def key(self) -> str:
        return METRIC_KEY_EXPOSURE

    @property
    def label(self) -> str:
        return METRIC_LABEL_EXPOSURE

    @property
    def description(self) -> str:
        return METRIC_DESCRIPTION_EXPOSURE

    @property
    def unit(self) -> str:
        return METRIC_UNIT_PERCENT

    @property
    def higher_is_better(self) -> bool:
        """Neither direction is better on its own: a strategy earning the same
        return from fewer sessions in the market took less risk to get it, so
        the table treats less exposure as the preferable side of a tie."""
        return False

    def is_measurable(self, activity: SimulationActivity) -> bool:
        return activity.total_sessions > 0

    def compute_from_activity(self, activity: SimulationActivity) -> float:
        return activity.sessions_in_market / activity.total_sessions
