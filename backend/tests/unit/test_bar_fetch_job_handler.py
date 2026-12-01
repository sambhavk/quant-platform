"""The bar-fetch job's result document (S-25.2 G-2).

Why this is a unit test and not an API case: the distinction it guards is
between two jobs that both wrote nothing. One found nothing at the vendor and
is labelled "nothing to fetch"; the other found the window already stored and
is an ordinary up-to-date sync. Nothing in the database tells them apart, so
the reason has to be decided here.
"""

from __future__ import annotations

from datetime import date

from app.constants.jobs import JOB_REASON_NO_BARS_AT_VENDOR
from app.models.api.symbol_sync_result import SymbolSyncResult
from app.services.job_handlers.bar_fetch_job_handler import _reason

SYMBOL = "RELIANCE"
FIRST_DATE = date(2024, 1, 2)
LAST_DATE = date(2024, 3, 22)


def _result(
    bars_inserted: int = 0, bars_updated: int = 0, is_vendor_empty: bool = False
) -> SymbolSyncResult:
    stored = bars_inserted + bars_updated > 0
    return SymbolSyncResult(
        symbol=SYMBOL,
        bars_inserted=bars_inserted,
        bars_updated=bars_updated,
        first_date=FIRST_DATE if stored else None,
        last_date=LAST_DATE if stored else None,
        missing_trading_days=0,
        is_vendor_empty=is_vendor_empty,
    )


def test_a_vendor_with_no_bars_earns_the_reason() -> None:
    assert _reason([_result(is_vendor_empty=True)]) == JOB_REASON_NO_BARS_AT_VENDOR


def test_a_window_already_stored_writes_nothing_without_a_reason() -> None:
    """An idempotent re-sync updates zero rows. Labelling that "nothing to
    fetch" would tell the user the vendor has no data when it has all of it."""
    assert _reason([_result()]) is None


def test_one_symbol_with_bars_in_a_universe_sync_clears_the_reason() -> None:
    results = [_result(is_vendor_empty=True), _result(bars_inserted=60)]

    assert _reason(results) is None


def test_a_sync_of_no_symbols_has_no_reason() -> None:
    """A calendar-only sync carries no symbol ids, so there is nothing the
    vendor could have failed to supply."""
    assert _reason([]) is None
