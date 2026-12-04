"""What history a symbol holds, and how far it can be trusted.

Two signals ride along with the span, and both exist because the stored bars
alone cannot answer the question a reader is really asking.

`missing_trading_days` used to be sessions minus stored rows. Ingestion writes
a row for every session in a fetched span - carrying the last real close into
the ones the vendor did not supply - so after any sync that subtraction is
zero, whatever the vendor actually returned. Counting the carried rows as
missing is what makes the field a guard again: it answers how many sessions in
the covered range have no real price behind them, whether that is because no
row was written or because the row is invented.

The adjustment fields are the provenance of the last fetch. They
are nullable throughout, and a symbol with no recorded span reads back as
null rather than as a basis or a count: every bar stored before the span table
existed has no provenance, and reporting a default would claim one.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.models.api.bar_adjustment_span_record import BarAdjustmentSpanRecord
from app.models.api.bar_coverage import BarCoverage

NO_MISSING_DAYS = 0


class BarCoverageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_date: date | None
    last_date: date | None
    bar_count: int
    filled_bar_count: int
    missing_trading_days: int
    adjustment_basis: str | None
    adjustment_fetched_at: datetime | None
    adjustment_span_end_date: date | None
    discontinuous_span_count: int | None
    is_latest_join_discontinuous: bool | None

    @classmethod
    def from_coverage(
        cls,
        coverage: BarCoverage,
        trading_days: Sequence[date],
        latest_span: BarAdjustmentSpanRecord | None = None,
        discontinuous_span_count: int | None = None,
    ) -> BarCoverageResponse:
        """A session inside the covered range counts as missing when nothing
        was stored for it and when what was stored is carried; the session
        total comes from the stored calendar, because weekdays are not
        sessions.

        `discontinuous_span_count` is passed only when a span was recorded at
        all, so that no span and no discontinuity are distinguishable.
        """
        unwritten_days = max(len(trading_days) - coverage.bar_count, NO_MISSING_DAYS)
        return cls(
            first_date=coverage.first_date,
            last_date=coverage.last_date,
            bar_count=coverage.bar_count,
            filled_bar_count=coverage.filled_bar_count,
            missing_trading_days=unwritten_days + coverage.filled_bar_count,
            adjustment_basis=latest_span.adjustment_basis if latest_span else None,
            adjustment_fetched_at=latest_span.fetched_at if latest_span else None,
            adjustment_span_end_date=latest_span.span_end_date if latest_span else None,
            discontinuous_span_count=(
                discontinuous_span_count if latest_span is not None else None
            ),
            is_latest_join_discontinuous=(
                latest_span.is_join_discontinuous if latest_span else None
            ),
        )
