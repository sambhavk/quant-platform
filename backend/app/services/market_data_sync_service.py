"""Idempotent bar ingestion (S-6.3). The vendor is resolved from the symbol
row through the registry, so a second vendor changes nothing here."""

from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.constants.market import PRICE_COLUMNS
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.exceptions.insufficient_price_history_error import InsufficientPriceHistoryError
from app.exceptions.unknown_symbol_error import UnknownSymbolError
from app.models.api.symbol_sync_result import SymbolSyncResult
from app.models.orm.symbol import Symbol
from app.repositories.bar_repository import BarRepository
from app.repositories.price_source_registry import PriceSourceRegistry
from app.services.progress_reporter import ProgressReporter
from app.services.trading_calendar_service import TradingCalendarService

IS_FILLED_COLUMN = "is_filled"
FULL_PROGRESS = 1.0


class MarketDataSyncService:
    def __init__(
        self,
        bar_repository: BarRepository,
        price_source_registry: PriceSourceRegistry,
        calendar_service: TradingCalendarService,
        exchange: ExchangeAdapter,
        max_listing_lag_rows: int,
        session_factory: sessionmaker[Session],
    ) -> None:
        self._bar_repository = bar_repository
        self._price_source_registry = price_source_registry
        self._calendar_service = calendar_service
        self._exchange = exchange
        self._max_listing_lag_rows = max_listing_lag_rows
        self._session_factory = session_factory

    def sync_symbol(
        self, symbol_id: int, start_date: date, end_date: date, progress: ProgressReporter
    ) -> SymbolSyncResult:
        self._calendar_service.assert_covers(start_date, end_date)
        row = self._load_symbol(symbol_id)
        price_source = self._price_source_registry.get(row.vendor_key)
        fetched = price_source.fetch_bars(row.vendor_symbol, Timeframe.DAILY, start_date, end_date)
        calendar = self._calendar_service.get_trading_days(start_date, end_date)
        aligned, missing_trading_days = self._align_to_calendar(fetched, calendar)
        self._reject_late_listing(row, aligned)
        upsert = self._bar_repository.upsert_bars(symbol_id, aligned)
        progress.report(FULL_PROGRESS)
        return SymbolSyncResult(
            symbol=row.symbol,
            bars_inserted=upsert.bars_inserted,
            bars_updated=upsert.bars_updated,
            first_date=aligned.index[0].date() if not aligned.empty else None,
            last_date=aligned.index[-1].date() if not aligned.empty else None,
            missing_trading_days=missing_trading_days,
        )

    def sync_universe(
        self,
        symbol_ids: list[int],
        start_date: date,
        end_date: date,
        progress: ProgressReporter,
    ) -> list[SymbolSyncResult]:
        results: list[SymbolSyncResult] = []
        for index, symbol_id in enumerate(symbol_ids):
            progress.raise_if_cancelled()
            results.append(self.sync_symbol(symbol_id, start_date, end_date, _SilentProgress()))
            progress.report((index + 1) / len(symbol_ids))
        return results

    @staticmethod
    def _align_to_calendar(fetched: pd.DataFrame, calendar: list[date]) -> tuple[pd.DataFrame, int]:
        """Reindex onto the calendar, then forward-fill and backward-fill in
        that order: the ML4T fill convention. A row the vendor did not supply
        is marked is_filled so a backtest can tell a real session from a
        carried price."""
        if not calendar:
            return fetched.assign(**{IS_FILLED_COLUMN: False}), 0
        index = pd.DatetimeIndex(pd.to_datetime(pd.Series(calendar)))
        reindexed = fetched.reindex(index)
        missing_mask = reindexed[list(PRICE_COLUMNS)].isna().all(axis=1)
        filled = reindexed.ffill().bfill()
        filled[IS_FILLED_COLUMN] = missing_mask.to_numpy()
        return filled, int(missing_mask.sum())

    def _reject_late_listing(self, row: Symbol, aligned: pd.DataFrame) -> None:
        """A symbol listed inside the range has leading rows no fill can
        honestly produce. One with listed_on set has been accounted for."""
        if row.listed_on is not None or aligned.empty:
            return
        leading = 0
        for is_filled in aligned[IS_FILLED_COLUMN]:
            if not is_filled:
                break
            leading += 1
        if leading > self._max_listing_lag_rows:
            raise InsufficientPriceHistoryError(
                details={
                    "symbol": row.symbol,
                    "leading_filled_rows": leading,
                    "max_listing_lag_rows": self._max_listing_lag_rows,
                }
            )

    def _load_symbol(self, symbol_id: int) -> Symbol:
        with self._session_factory() as session:
            statement = select(Symbol).where(Symbol.id == symbol_id)
            row = session.scalars(statement).one_or_none()
            if row is None:
                raise UnknownSymbolError(details={"symbol_id": symbol_id})
            session.expunge(row)
            return row


class _SilentProgress:
    """A universe sync reports once per symbol, so the per-symbol call must not
    report 1.0 for the whole job."""

    def report(self, fraction: float) -> None:
        del fraction

    def raise_if_cancelled(self) -> None:
        return
