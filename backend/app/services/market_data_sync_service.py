"""Idempotent bar ingestion. The vendor is resolved from the symbol
row through the registry, so a second vendor changes nothing here."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from app.constants.errors import (
    DETAIL_KEY_LEADING_UNFILLABLE_ROWS,
    DETAIL_KEY_MAX_LISTING_LAG_ROWS,
    DETAIL_KEY_SYMBOL,
)
from app.constants.market import PRICE_COLUMNS
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.market.timeframe import Timeframe
from app.exceptions.insufficient_price_history_error import InsufficientPriceHistoryError
from app.models.api.symbol_record import SymbolRecord
from app.models.api.symbol_sync_result import SymbolSyncResult
from app.repositories.bar_repository import BarRepository
from app.repositories.price_source_registry import PriceSourceRegistry
from app.repositories.symbol_repository import SymbolRepository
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
        symbol_repository: SymbolRepository,
    ) -> None:
        self._bar_repository = bar_repository
        self._price_source_registry = price_source_registry
        self._calendar_service = calendar_service
        self._exchange = exchange
        self._max_listing_lag_rows = max_listing_lag_rows
        self._symbol_repository = symbol_repository

    def sync_symbol(
        self, symbol_id: int, start_date: date, end_date: date, progress: ProgressReporter
    ) -> SymbolSyncResult:
        self._calendar_service.assert_covers(start_date, end_date)
        row = self._symbol_repository.get(symbol_id)
        price_source = self._price_source_registry.get(row.vendor_key)
        fetched = price_source.fetch_bars(row.vendor_symbol, Timeframe.DAILY, start_date, end_date)
        if fetched.empty:
            return self._nothing_at_vendor(row.symbol, progress)
        calendar = self._calendar_service.get_trading_days(start_date, end_date)
        aligned, missing_trading_days = self._align_to_calendar(fetched, calendar)
        self._reject_late_listing(row, len(calendar) - len(aligned))
        if aligned.empty:
            return self._nothing_at_vendor(row.symbol, progress)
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

    @staticmethod
    def _nothing_at_vendor(symbol: str, progress: ProgressReporter) -> SymbolSyncResult:
        """A window with no usable bars - a symbol listed after it, delisted
        before it, or one whose only bars fall outside the stored calendar and
        are trimmed by alignment. Reindexing an empty frame onto the calendar
        would fill every column from nothing and write a session's worth of
        nulls, so the fetch stops here and the job says so in its result."""
        progress.report(FULL_PROGRESS)
        return SymbolSyncResult(
            symbol=symbol,
            bars_inserted=0,
            bars_updated=0,
            first_date=None,
            last_date=None,
            missing_trading_days=0,
            is_vendor_empty=True,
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
        """Reindex onto the calendar and forward-fill only. A row the vendor
        did not supply is carried from the last real bar and marked is_filled,
        so a backtest can tell a real session from a carried price.

        The leading gap - the sessions before the vendor's first bar - has no
        prior bar to carry and is trimmed away instead. Back-filling it would
        seed the start of the window with a price from later in it: a look-ahead
        at exactly the boundary the purge machinery exists to protect. The
        trimmed rows are not lost; the caller measures them against the listing
        lag and refuses a symbol whose history genuinely starts inside the range.
        """
        if not calendar:
            return fetched.assign(**{IS_FILLED_COLUMN: False}), 0
        index = pd.DatetimeIndex(pd.to_datetime(pd.Series(calendar)))
        reindexed = fetched.reindex(index)
        missing_mask = reindexed[list(PRICE_COLUMNS)].isna().all(axis=1)
        filled = reindexed.ffill()
        unfillable_mask = filled[list(PRICE_COLUMNS)].isna().all(axis=1)
        populated = filled.loc[~unfillable_mask].copy()
        carried = missing_mask.loc[populated.index]
        populated[IS_FILLED_COLUMN] = carried.to_numpy()
        return populated, int(carried.sum())

    def _reject_late_listing(self, row: SymbolRecord, leading_unfillable_rows: int) -> None:
        """A symbol listed inside the range has leading sessions no honest fill
        can produce, so alignment dropped them. A few are a holiday-edge
        artefact and the trim is enough; more than the listing lag means the
        range reaches back before the symbol existed, and the caller asked for
        history that is not there. One with listed_on set has been accounted
        for."""
        if row.listed_on is not None:
            return
        if leading_unfillable_rows > self._max_listing_lag_rows:
            raise InsufficientPriceHistoryError(
                details={
                    DETAIL_KEY_SYMBOL: row.symbol,
                    DETAIL_KEY_LEADING_UNFILLABLE_ROWS: leading_unfillable_rows,
                    DETAIL_KEY_MAX_LISTING_LAG_ROWS: self._max_listing_lag_rows,
                }
            )


class _SilentProgress:
    """A universe sync reports once per symbol, so the per-symbol call must not
    report 1.0 for the whole job."""

    def report(self, fraction: float, detail: dict[str, Any] | None = None) -> None:
        del fraction, detail

    def raise_if_cancelled(self) -> None:
        return
