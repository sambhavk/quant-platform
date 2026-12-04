"""The seam between work that reads bars and the fetching that fills them.

A reader asks for coverage and does not care whether that means a vendor call,
because the two implementations are a policy choice, not a branch: the real
service fetches, and NullBarCoverage does nothing when
AUTO_FETCH_MISSING_BARS is off. Depending on this protocol is also what lets a
unit test of warmup or window arithmetic run with no vendor and no symbol row.
"""

from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable


@runtime_checkable
class BarCoverage(Protocol):
    def ensure_calendar_covers(
        self, start_date: date, end_date: date, lookback_sessions: int = 0
    ) -> None:
        """Make the stored calendar reach past both bounds, and
        `lookback_sessions` further back than the start for an indicator
        warmup."""

    def ensure_covered(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
        force_full_refetch: bool = False,
    ) -> None:
        """Make the stored bars of one symbol cover the span, without leaving
        the symbol's history in disconnected pieces.

        `force_full_refetch` re-fetches the whole history as one span so that
        all of it sits on one price-adjustment basis. It overwrites
        stored bars, so no reader passes it: it is a caller's explicit repair.
        """
