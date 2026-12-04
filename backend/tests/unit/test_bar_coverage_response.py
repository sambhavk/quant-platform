"""What a coverage read says about how far the stored history can be trusted.

`missing_trading_days` was sessions minus stored rows, which ingestion made
meaningless: it writes a row for every session in a fetched span, carrying the
last real close into the ones the vendor did not supply, so the subtraction is
zero after any sync however much of the span was invented. The
cases here pin the field's new meaning - sessions with no real price behind
them - and the one rule the adjustment provenance must obey: no recorded span
reads back as absent, never as a basis or a count.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from app.constants.price_adjustment import ADJUSTMENT_BASIS_AUTO_ADJUSTED
from app.models.api.bar_adjustment_span_record import BarAdjustmentSpanRecord
from app.models.api.bar_coverage import BarCoverage
from app.models.api.bar_coverage_response import BarCoverageResponse

SYMBOL_ID = 7
VENDOR_KEY = "yfinance"
FIRST_SESSION = date(2024, 1, 1)
SESSION_COUNT = 10
CARRIED_BAR_COUNT = 4
UNWRITTEN_SESSION_COUNT = 2
NO_DAYS = 0
DISCONTINUOUS_SPAN_COUNT = 1
FETCHED_AT = datetime(2024, 6, 1, tzinfo=UTC)
SESSIONS = [FIRST_SESSION + timedelta(days=offset) for offset in range(SESSION_COUNT)]


def _coverage(bar_count: int, filled_bar_count: int) -> BarCoverage:
    return BarCoverage(
        first_date=SESSIONS[0],
        last_date=SESSIONS[-1],
        bar_count=bar_count,
        filled_bar_count=filled_bar_count,
    )


def _span(is_join_discontinuous: bool) -> BarAdjustmentSpanRecord:
    return BarAdjustmentSpanRecord(
        symbol_id=SYMBOL_ID,
        vendor_key=VENDOR_KEY,
        adjustment_basis=ADJUSTMENT_BASIS_AUTO_ADJUSTED,
        span_start_date=SESSIONS[0],
        span_end_date=SESSIONS[-1],
        fetched_at=FETCHED_AT,
        join_date=SESSIONS[0],
        join_close_before=None,
        join_close_after=None,
        is_join_discontinuous=is_join_discontinuous,
    )


def test_carried_bars_count_as_missing_trading_days() -> None:
    """The case the old definition could not see: a row per session, and four
    of those rows invented."""
    response = BarCoverageResponse.from_coverage(
        _coverage(SESSION_COUNT, CARRIED_BAR_COUNT), SESSIONS
    )

    assert response.filled_bar_count == CARRIED_BAR_COUNT
    assert response.missing_trading_days == CARRIED_BAR_COUNT


def test_unwritten_sessions_and_carried_bars_are_both_missing() -> None:
    written = SESSION_COUNT - UNWRITTEN_SESSION_COUNT
    response = BarCoverageResponse.from_coverage(_coverage(written, CARRIED_BAR_COUNT), SESSIONS)

    assert response.missing_trading_days == UNWRITTEN_SESSION_COUNT + CARRIED_BAR_COUNT


def test_a_fully_fetched_range_is_missing_nothing() -> None:
    response = BarCoverageResponse.from_coverage(_coverage(SESSION_COUNT, NO_DAYS), SESSIONS)

    assert response.missing_trading_days == NO_DAYS


def test_no_recorded_span_reports_absent_provenance() -> None:
    """Every bar stored before the span table existed has no provenance, and
    a default basis or a zero count would claim one."""
    response = BarCoverageResponse.from_coverage(_coverage(SESSION_COUNT, NO_DAYS), SESSIONS)

    assert response.adjustment_basis is None
    assert response.adjustment_fetched_at is None
    assert response.adjustment_span_end_date is None
    assert response.discontinuous_span_count is None
    assert response.is_latest_join_discontinuous is None


def test_a_recorded_span_reports_its_basis_and_its_joins() -> None:
    response = BarCoverageResponse.from_coverage(
        _coverage(SESSION_COUNT, NO_DAYS), SESSIONS, _span(True), DISCONTINUOUS_SPAN_COUNT
    )

    assert response.adjustment_basis == ADJUSTMENT_BASIS_AUTO_ADJUSTED
    assert response.adjustment_fetched_at == FETCHED_AT
    assert response.adjustment_span_end_date == SESSIONS[-1]
    assert response.discontinuous_span_count == DISCONTINUOUS_SPAN_COUNT
    assert response.is_latest_join_discontinuous is True


def test_a_clean_join_is_reported_as_clean_rather_than_absent() -> None:
    """Zero discontinuities is a real statement once a span exists, and must
    not collapse into the no-span case."""
    response = BarCoverageResponse.from_coverage(
        _coverage(SESSION_COUNT, NO_DAYS), SESSIONS, _span(False), NO_DAYS
    )

    assert response.discontinuous_span_count == NO_DAYS
    assert response.is_latest_join_discontinuous is False
