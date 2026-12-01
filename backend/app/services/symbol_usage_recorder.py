"""Records that somebody worked with a ticker (S-25.2 G-3).

The Tickers table's "Last used" column is about intent, not about data: a
ticker's bars say when the market traded and when they were fetched, neither
of which is when a person last looked at it. Only the paths that mean work -
planning a plot's fetch and submitting a run - record it, so listing the table
does not make every ticker look freshly used.

One service rather than the two callers writing their own update, because the
moment has to come from one clock and the column has to mean one thing.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.repositories.symbol_repository import SymbolRepository


class SymbolUsageRecorder:
    def __init__(self, symbol_repository: SymbolRepository) -> None:
        self._symbol_repository = symbol_repository

    def record_by_id(self, symbol_id: int) -> None:
        """For the callers that already hold the row's id, which is every
        caller that started from a saved strategy version."""
        self._symbol_repository.touch_last_used_by_id(symbol_id, datetime.now(UTC))

    def record(self, symbol: str) -> None:
        """By ticker, for the one caller that has no id. Now, in UTC, because
        the column is a timestamptz and the screen renders it in the
        exchange's zone. Silent when the ticker matches no row: a plot of a
        symbol that is not in the universe fails for its own reasons, and this
        must not be one of them."""
        self._symbol_repository.touch_last_used(symbol, datetime.now(UTC))
