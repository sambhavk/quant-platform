"""Make the stored history cover the span a piece of work asked for.

Two rules, and everything here follows from them.

**No work stops because the bars are not stored yet.** A plot, a backtest or a
fit that names a span nobody has opened before fetches that span and keeps it,
rather than refusing or drawing short. The fetch is on the request path, which
the bar-fetch endpoints deliberately avoid (R-12); that is the trade, and it is
made here alone so every reader behaves the same way.

**A symbol's history is never left in broken batches.** Asking for 2025 when
2023 is stored does not fetch 2025 alone: the fetch starts at the last session
already held, so the two spans join. The same holds backwards. A hole between
two stored spans could never be noticed by a later read - the bars either side
of it look complete - so the only safe moment to prevent one is the moment the
second span is fetched.
"""

from __future__ import annotations

from datetime import date

from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.repositories.bar_repository import BarRepository
from app.repositories.symbol_repository import SymbolRepository
from app.services.market_data_sync_service import MarketDataSyncService
from app.services.silent_progress_reporter import SilentProgressReporter
from app.services.trading_calendar_service import TradingCalendarService

FIRST_SESSION = 0
LAST_SESSION = -1


class BarCoverageService:
    def __init__(
        self,
        bar_repository: BarRepository,
        symbol_repository: SymbolRepository,
        calendar_service: TradingCalendarService,
        market_data_sync_service: MarketDataSyncService,
        exchange: ExchangeAdapter,
    ) -> None:
        self._bar_repository = bar_repository
        self._symbol_repository = symbol_repository
        self._calendar_service = calendar_service
        self._market_data_sync_service = market_data_sync_service
        self._exchange = exchange

    def ensure_calendar_covers(
        self, start_date: date, end_date: date, lookback_sessions: int = 0
    ) -> None:
        """Grow the calendar, which every window check and every warmup reads
        before it can say anything about a span."""
        self._calendar_service.ensure_covers(start_date, end_date, lookback_sessions)

    def ensure_covered(self, symbol: str, start_date: date, end_date: date) -> None:
        """Fetch whatever the span is missing, contiguously with what is held.

        A ticker with no stored symbol row is left alone: creating one is the
        Tickers screen's decision, and the reader's own unknown-symbol refusal
        is the honest answer. A span with no sessions in it - a future window, or one
        inside a long holiday - needs no fetch either.
        """
        self._calendar_service.ensure_covers(start_date, end_date)
        record = self._symbol_repository.find_by_symbol(
            self._exchange.key, self._exchange.normalize_symbol(symbol)
        )
        if record is None or record.id is None:
            return
        sessions = self._calendar_service.get_trading_days(start_date, end_date)
        if not sessions:
            return
        for window_start, window_end in self._missing_windows(
            record.id, record.symbol, sessions[FIRST_SESSION], sessions[LAST_SESSION]
        ):
            self._market_data_sync_service.sync_symbol(
                record.id, window_start, window_end, SilentProgressReporter()
            )

    def _missing_windows(
        self, symbol_id: int, symbol: str, start_date: date, end_date: date
    ) -> tuple[tuple[date, date], ...]:
        """The spans to fetch so that the stored history covers this one and
        stays in one piece.

        Each extension window ends on, rather than next to, the session already
        held at that edge. Re-fetching that one session costs an upsert that
        writes nothing and removes any question of an off-by-one gap opening
        between the two spans.
        """
        coverage = self._bar_repository.get_symbol_coverage(symbol_id)
        if coverage.first_date is None or coverage.last_date is None:
            return ((start_date, end_date),)
        windows: list[tuple[date, date]] = []
        if start_date < coverage.first_date:
            windows.append((start_date, coverage.first_date))
        if end_date > coverage.last_date:
            windows.append((coverage.last_date, end_date))
        if windows:
            return tuple(windows)
        return self._window_for_internal_gap(symbol, start_date, end_date)

    def _window_for_internal_gap(
        self, symbol: str, start_date: date, end_date: date
    ) -> tuple[tuple[date, date], ...]:
        """A span inside the stored range that still holds fewer bars than it
        has sessions. Ingestion aligns a fetched span to the calendar, so a
        hole means the span was never fetched as one - history written before
        the contiguity rule, or around a calendar that has since grown."""
        sessions = len(self._calendar_service.get_trading_days(start_date, end_date))
        held = self._bar_repository.count_bars(symbol, start_date, end_date)
        if held < sessions:
            return ((start_date, end_date),)
        return ()
