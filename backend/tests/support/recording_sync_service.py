"""A sync service that records the windows it is asked for and fetches none."""

from __future__ import annotations

from datetime import date

from app.models.api.symbol_sync_result import SymbolSyncResult
from app.services.market_data_sync_service import MarketDataSyncService
from app.services.progress_reporter import ProgressReporter


class RecordingSyncService(MarketDataSyncService):
    """Stands in for ingestion where the subject is which spans a caller
    decides to fetch. The service it replaces would call out to the vendor, so
    a case asserting on boundaries must not use one."""

    def __init__(self) -> None:
        self.windows: list[tuple[date, date]] = []

    def sync_symbol(
        self, symbol_id: int, start_date: date, end_date: date, progress: ProgressReporter
    ) -> SymbolSyncResult:
        del symbol_id, progress
        self.windows.append((start_date, end_date))
        return SymbolSyncResult(
            symbol="",
            bars_inserted=0,
            bars_updated=0,
            first_date=start_date,
            last_date=end_date,
            missing_trading_days=0,
        )
