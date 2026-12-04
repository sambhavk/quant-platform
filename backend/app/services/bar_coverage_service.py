"""Make the stored history cover the span a piece of work asked for.

Two rules, and everything here follows from them.

**No work stops because the bars are not stored yet.** A plot, a backtest or a
fit that names a span nobody has opened before fetches that span and keeps it,
rather than refusing or drawing short. The fetch is on the request path, which
the bar-fetch endpoints deliberately avoid; that is the trade, and it is
made here alone so every reader behaves the same way.

**A symbol's history is never left in broken batches.** Asking for 2025 when
2023 is stored does not fetch 2025 alone: the fetch starts at the last session
already held, so the two spans join. The same holds backwards. A hole between
two stored spans could never be noticed by a later read - the bars either side
of it look complete - so the only safe moment to prevent one is the moment the
second span is fetched.

A third concern rides on the second. The vendor adjusts prices as
of the moment of the call, so two spans fetched either side of a split or a
large dividend are on different price scales, and the join between them carries
a step and a return that never happened. Because an extension window ends on -
rather than next to - the session already stored at that edge, that one session
is fetched under both bases, and comparing its close before and after the write
is the only direct evidence a basis change leaves. Every fetch records its
basis and fetch time; a moved join is logged and persisted as such. Nothing is
rewritten: putting a history back onto one basis means re-fetching all of it,
which a caller asks for explicitly and never happens on its own.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from app.config.logging_config import get_logger
from app.constants.market import CLOSE_COLUMN
from app.constants.price_adjustment import ADJUSTMENT_BASIS_CHANGED, JOIN_BASIS_TOLERANCE
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.exceptions.missing_bar_data_error import MissingBarDataError
from app.exceptions.unknown_symbol_error import UnknownSymbolError
from app.models.api.bar_adjustment_span_record import BarAdjustmentSpanRecord
from app.models.api.bar_fetch_window import BarFetchWindow
from app.models.api.symbol_record import SymbolRecord
from app.repositories.bar_adjustment_span_repository import BarAdjustmentSpanRepository
from app.repositories.bar_repository import BarRepository
from app.repositories.price_source_registry import PriceSourceRegistry
from app.repositories.symbol_repository import SymbolRepository
from app.services.market_data_sync_service import MarketDataSyncService
from app.services.silent_progress_reporter import SilentProgressReporter
from app.services.trading_calendar_service import TradingCalendarService

FIRST_SESSION = 0
LAST_SESSION = -1
# A one-session read returns one row.
ONLY_ROW = 0

logger = get_logger(__name__)


class BarCoverageService:
    def __init__(
        self,
        bar_repository: BarRepository,
        symbol_repository: SymbolRepository,
        calendar_service: TradingCalendarService,
        market_data_sync_service: MarketDataSyncService,
        exchange: ExchangeAdapter,
        adjustment_span_repository: BarAdjustmentSpanRepository,
        price_source_registry: PriceSourceRegistry,
    ) -> None:
        self._bar_repository = bar_repository
        self._symbol_repository = symbol_repository
        self._calendar_service = calendar_service
        self._market_data_sync_service = market_data_sync_service
        self._exchange = exchange
        self._adjustment_span_repository = adjustment_span_repository
        self._price_source_registry = price_source_registry

    def ensure_calendar_covers(
        self, start_date: date, end_date: date, lookback_sessions: int = 0
    ) -> None:
        """Grow the calendar, which every window check and every warmup reads
        before it can say anything about a span."""
        self._calendar_service.ensure_covers(start_date, end_date, lookback_sessions)

    def ensure_covered(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
        force_full_refetch: bool = False,
    ) -> None:
        """Fetch whatever the span is missing, contiguously with what is held.

        A ticker with no stored symbol row is left alone: creating one is the
        Tickers screen's decision, and the reader's own unknown-symbol refusal
        is the honest answer. A span with no sessions in it - a future window, or one
        inside a long holiday - needs no fetch either.

        `force_full_refetch` re-fetches the whole stored history as one span, on
        one adjustment basis, which is the only way to resolve a basis mismatch
        the join detection has reported. It overwrites stored bars, so it is a
        caller's explicit decision and never a consequence of a read.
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
        for window in self._fetch_windows(
            record.id,
            record.symbol,
            sessions[FIRST_SESSION],
            sessions[LAST_SESSION],
            force_full_refetch,
        ):
            self._fetch_and_record(record.id, record, window)

    def _fetch_and_record(
        self, symbol_id: int, record: SymbolRecord, window: BarFetchWindow
    ) -> None:
        """One span fetched, and its adjustment provenance written beside it."""
        close_before = self._close_at(record.symbol, window.join_date)
        self._market_data_sync_service.sync_symbol(
            symbol_id, window.start_date, window.end_date, SilentProgressReporter()
        )
        close_after = self._close_at(record.symbol, window.join_date)
        is_discontinuous = _has_basis_moved(close_before, close_after)
        if is_discontinuous:
            logger.bind(
                symbol=record.symbol,
                join_date=str(window.join_date),
                close_before=close_before,
                close_after=close_after,
            ).warning(ADJUSTMENT_BASIS_CHANGED)
        self._adjustment_span_repository.record_span(
            BarAdjustmentSpanRecord(
                symbol_id=symbol_id,
                vendor_key=record.vendor_key,
                adjustment_basis=self._price_source_registry.get(
                    record.vendor_key
                ).adjustment_basis,
                span_start_date=window.start_date,
                span_end_date=window.end_date,
                fetched_at=datetime.now(UTC),
                join_date=window.join_date,
                join_close_before=close_before,
                join_close_after=close_after,
                is_join_discontinuous=is_discontinuous,
            )
        )

    def _close_at(self, symbol: str, trade_date: date | None) -> float | None:
        """The stored close of one session, or None when there is no bar to
        read. Absent rather than zero: a span written before any of this
        existed has nothing to compare against, and a zero would read as a
        price."""
        if trade_date is None:
            return None
        try:
            frame = self._bar_repository.get_bar_frame(
                symbol, trade_date, trade_date, (CLOSE_COLUMN,)
            )
        except (MissingBarDataError, UnknownSymbolError):
            return None
        if frame.empty:
            return None
        return float(frame[CLOSE_COLUMN].iloc[ONLY_ROW])

    def _fetch_windows(
        self,
        symbol_id: int,
        symbol: str,
        start_date: date,
        end_date: date,
        force_full_refetch: bool,
    ) -> tuple[BarFetchWindow, ...]:
        """The spans to fetch so that the stored history covers this one and
        stays in one piece.

        Each extension window ends on, rather than next to, the session already
        held at that edge. Re-fetching that one session costs an upsert that
        writes nothing when the basis has not moved, removes any question of an
        off-by-one gap opening between the two spans, and is the one place a
        basis change can be seen.
        """
        coverage = self._bar_repository.get_symbol_coverage(symbol_id)
        if coverage.first_date is None or coverage.last_date is None:
            return (BarFetchWindow(start_date, end_date, join_date=None),)
        if force_full_refetch:
            return (
                BarFetchWindow(
                    min(start_date, coverage.first_date),
                    max(end_date, coverage.last_date),
                    join_date=None,
                ),
            )
        windows: list[BarFetchWindow] = []
        if start_date < coverage.first_date:
            windows.append(BarFetchWindow(start_date, coverage.first_date, coverage.first_date))
        if end_date > coverage.last_date:
            windows.append(BarFetchWindow(coverage.last_date, end_date, coverage.last_date))
        if windows:
            return tuple(windows)
        return self._window_for_internal_gap(symbol, start_date, end_date)

    def _window_for_internal_gap(
        self, symbol: str, start_date: date, end_date: date
    ) -> tuple[BarFetchWindow, ...]:
        """A span inside the stored range that still holds fewer bars than it
        has sessions. Ingestion aligns a fetched span to the calendar, so a
        hole means the span was never fetched as one - history written before
        the contiguity rule, or around a calendar that has since grown. It
        joins onto nothing: both edges are already stored, so there is no one
        session that distinguishes the two bases."""
        sessions = len(self._calendar_service.get_trading_days(start_date, end_date))
        held = self._bar_repository.count_bars(symbol, start_date, end_date)
        if held < sessions:
            return (BarFetchWindow(start_date, end_date, join_date=None),)
        return ()


def _has_basis_moved(close_before: float | None, close_after: float | None) -> bool:
    """One session, fetched twice. Under one basis it comes back at one price;
    a relative move past the tolerance means the vendor has re-adjusted, and
    every stored bar older than that session is now on the stale basis."""
    if close_before is None or close_after is None:
        return False
    return abs(close_after - close_before) / close_before > JOIN_BASIS_TOLERANCE
