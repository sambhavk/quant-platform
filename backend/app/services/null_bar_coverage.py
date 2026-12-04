"""Coverage that fetches nothing."""

from __future__ import annotations

from datetime import date


class NullBarCoverage:
    """What AUTO_FETCH_MISSING_BARS off means, as an object.

    With this in place a span nobody has fetched stays missing and the reader's
    own refusal is the answer - the behaviour an offline session wants, and the
    behaviour the test suites need so that no assertion depends on the vendor.
    """

    def ensure_calendar_covers(
        self, start_date: date, end_date: date, lookback_sessions: int = 0
    ) -> None:
        """Deliberately empty: nothing may be fetched."""
        del start_date, end_date, lookback_sessions

    def ensure_covered(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
        force_full_refetch: bool = False,
    ) -> None:
        """Deliberately empty: nothing may be fetched."""
        del symbol, start_date, end_date, force_full_refetch
