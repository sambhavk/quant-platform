"""What history a symbol holds, as the API returns it (S-8.2)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.api.bar_coverage import BarCoverage

NO_MISSING_DAYS = 0


class BarCoverageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_date: date | None
    last_date: date | None
    bar_count: int
    missing_trading_days: int

    @classmethod
    def from_coverage(
        cls, coverage: BarCoverage, trading_days: Sequence[date]
    ) -> BarCoverageResponse:
        """A session inside the covered range with no bar is missing; the
        comparison is against the stored calendar, because weekdays are not
        sessions."""
        return cls(
            first_date=coverage.first_date,
            last_date=coverage.last_date,
            bar_count=coverage.bar_count,
            missing_trading_days=max(len(trading_days) - coverage.bar_count, NO_MISSING_DAYS),
        )
