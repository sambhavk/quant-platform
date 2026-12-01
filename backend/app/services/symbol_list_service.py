"""The Tickers table's rows, assembled from three reads (S-8.2, S-25.2 G-3).

The screen prints the symbol's own columns, the span of bars stored for it and
how many strategies reference it. Those live in three places - the symbols
table, the timeframe's bar table and the strategies table - and the repository
that owns each one answers for it, so no query reaches across a boundary and
no layer below knows what a table row looks like on screen.

Three reads for any page size rather than one per row: a six-row table used to
cost six round trips to `GET /api/symbols/{id}/coverage`, which is the defect
G-3 exists to fix.
"""

from __future__ import annotations

from app.models.api.symbol_summary_response import NO_STRATEGIES, SymbolSummaryResponse
from app.repositories.bar_repository import BarRepository
from app.repositories.symbol_repository import SymbolRepository


class SymbolListService:
    def __init__(self, symbol_repository: SymbolRepository, bar_repository: BarRepository) -> None:
        self._symbol_repository = symbol_repository
        self._bar_repository = bar_repository

    def list_rows(
        self,
        limit: int,
        offset: int,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> tuple[SymbolSummaryResponse, ...]:
        """The page's rows. The router turns them into a `Page`, because
        pagination is an HTTP concern and a service may not import a router."""
        records = self._symbol_repository.list_symbols(limit, offset, is_active, search)
        symbol_ids = [record.id for record in records if record.id is not None]
        coverages = self._bar_repository.list_coverage(symbol_ids)
        strategy_counts = self._symbol_repository.count_strategies_by_symbol(symbol_ids)
        return tuple(
            SymbolSummaryResponse.from_record(
                record,
                coverages.get(record.id or 0),
                strategy_counts.get(record.id or 0, NO_STRATEGIES),
            )
            for record in records
        )

    def count_rows(self, is_active: bool | None = None, search: str | None = None) -> int:
        return self._symbol_repository.count_symbols(is_active, search)
