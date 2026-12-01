"""One row of the Strategies table (S-8.5, S-25.2 G-3).

A subclass rather than a wider `StrategyResponse`, for the same reason
`StrategyDetailResponse` is one: the create endpoint returns a strategy that
has no runs and no best Sharpe yet, and answering `run_count: 0` there is
accurate only by accident. Here every field is read for the page.
"""

from __future__ import annotations

from datetime import datetime

from app.models.api.strategy_aggregates import StrategyAggregates
from app.models.api.strategy_response import StrategyResponse
from app.models.api.strategy_summary import StrategySummary


class StrategyListResponse(StrategyResponse):
    version_count: int
    runnability: str
    latest_version_number: int | None = None
    learner_key: str | None = None
    indicator_pin_state: str | None = None
    best_sharpe: float | None = None
    run_count: int = 0
    changed_at: datetime | None = None

    @classmethod
    def from_aggregates(
        cls,
        summary: StrategySummary,
        aggregates: StrategyAggregates,
        runnability: str,
        indicator_pin_state: str | None,
    ) -> StrategyListResponse:
        """`indicator_pin_state` is None for a strategy with no version and
        for one whose version pins no indicator configuration: there is
        nothing for the badge to be behind."""
        return cls(
            **cls.shared_fields(summary),
            version_count=aggregates.version_count,
            latest_version_number=aggregates.latest_version_number,
            learner_key=aggregates.learner_key,
            runnability=runnability,
            indicator_pin_state=indicator_pin_state,
            best_sharpe=aggregates.best_sharpe,
            run_count=aggregates.run_count,
            changed_at=aggregates.changed_at,
        )
