"""The market-data job (S-6.18, S-24.17)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.config.logging_config import get_logger
from app.constants.jobs import JOB_TYPE_MARKET_DATA_SYNC
from app.constants.log_events import MARKET_DATA_SYMBOL_SYNCED
from app.models.api.job_payloads import MarketDataSyncPayload
from app.services.job_handler import JobHandler
from app.services.market_data_sync_service import MarketDataSyncService
from app.services.progress_reporter import ProgressReporter
from app.services.trading_calendar_service import TradingCalendarService

logger = get_logger(__name__)


class MarketDataSyncJobHandler(JobHandler):
    def __init__(
        self,
        calendar_service: TradingCalendarService,
        sync_service: MarketDataSyncService,
    ) -> None:
        self._calendar_service = calendar_service
        self._sync_service = sync_service

    @property
    def job_type(self) -> str:
        return JOB_TYPE_MARKET_DATA_SYNC

    @property
    def payload_model(self) -> type[BaseModel]:
        return MarketDataSyncPayload

    def execute(self, payload: dict[str, Any], progress: ProgressReporter) -> dict[str, Any]:
        """The calendar is synced first when asked, because a bar can only be
        stored on a date the calendar already holds (S-7.3)."""
        request = MarketDataSyncPayload.model_validate(payload)
        calendar_rows = 0
        if request.sync_calendar:
            calendar_rows = self._calendar_service.sync_calendar(
                request.start_date, request.end_date
            )
        results = self._sync_service.sync_universe(
            request.symbol_ids, request.start_date, request.end_date, progress
        )
        for result in results:
            logger.bind(
                symbol=result.symbol,
                bars_inserted=result.bars_inserted,
                bars_updated=result.bars_updated,
                missing_trading_days=result.missing_trading_days,
            ).info(MARKET_DATA_SYMBOL_SYNCED)
        return {
            "calendar_rows_inserted": calendar_rows,
            "symbols": [
                {
                    "symbol": result.symbol,
                    "bars_inserted": result.bars_inserted,
                    "bars_updated": result.bars_updated,
                    "missing_trading_days": result.missing_trading_days,
                    "first_date": str(result.first_date) if result.first_date else None,
                    "last_date": str(result.last_date) if result.last_date else None,
                }
                for result in results
            ],
        }
