"""The raw per-run activity aggregates a metric is derived from.

Only counts, notionals and the paired round trips: the ratios themselves
(exposure, turnover, hit rate, profit factor) are the metric calculators'
business. Keeping the division out of here means two metrics can disagree
about the denominator without the simulator having to pick one.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.domain.simulation.round_trip import RoundTrip


@dataclass(frozen=True, slots=True)
class SimulationActivity:
    # Sessions on which any symbol was held away from flat, over the sessions
    # the walk covered: exposure is the first divided by the second.
    sessions_in_market: int
    total_sessions: int
    # Absolute notional filled across the whole walk, and the mean marked
    # equity of the walk: turnover is the first divided by the second.
    traded_notional: Decimal
    average_equity: Decimal
    round_trips: tuple[RoundTrip, ...]
