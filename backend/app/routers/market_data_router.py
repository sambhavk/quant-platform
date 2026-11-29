"""The market-data endpoints (S-8.2).

Both syncs enqueue a job and return 202: a vendor fetch does not belong on the
request path (R-12). The repeated idempotency rule lives in the job
repository, so a repeated key returns the job that is already running.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.constants.endpoints import (
    HTTP_STATUS_ACCEPTED,
    MARKET_DATA_BARS,
    MARKET_DATA_CALENDAR_SYNC,
    MARKET_DATA_SYNC,
)
from app.constants.jobs import JOB_TYPE_MARKET_DATA_SYNC
from app.constants.market import PRICE_COLUMNS
from app.models.api.bar_series_response import BarSeriesResponse
from app.models.api.calendar_sync_request import CalendarSyncRequest
from app.models.api.job_accepted_response import JobAcceptedResponse
from app.models.api.job_payloads import MarketDataSyncPayload
from app.models.api.market_data_sync_request import MarketDataSyncRequest
from app.repositories.bar_repository import BarRepository
from app.repositories.job_repository import JobRepository
from app.repositories.symbol_repository import SymbolRepository
from app.routers.job_submission import accepted
from app.routers.providers import get_bar_repository, get_job_repository, get_symbol_repository

router = APIRouter(tags=["market-data"])

InjectedJobs = Annotated[JobRepository, Depends(get_job_repository)]
InjectedSymbols = Annotated[SymbolRepository, Depends(get_symbol_repository)]
InjectedBars = Annotated[BarRepository, Depends(get_bar_repository)]
ColumnsQuery = Annotated[list[str] | None, Query()]


@router.post(
    MARKET_DATA_CALENDAR_SYNC,
    response_model=JobAcceptedResponse,
    status_code=HTTP_STATUS_ACCEPTED,
)
def sync_calendar(request: CalendarSyncRequest, jobs: InjectedJobs) -> JobAcceptedResponse:
    payload = MarketDataSyncPayload(
        start_date=request.start_date, end_date=request.end_date, sync_calendar=True
    )
    return accepted(jobs, JOB_TYPE_MARKET_DATA_SYNC, payload, None)


@router.post(MARKET_DATA_SYNC, response_model=JobAcceptedResponse, status_code=HTTP_STATUS_ACCEPTED)
def sync_market_data(
    request: MarketDataSyncRequest, jobs: InjectedJobs, symbols: InjectedSymbols
) -> JobAcceptedResponse:
    for symbol_id in request.symbol_ids:
        symbols.get(symbol_id)
    payload = MarketDataSyncPayload(
        start_date=request.start_date,
        end_date=request.end_date,
        symbol_ids=request.symbol_ids,
        sync_calendar=False,
    )
    return accepted(jobs, JOB_TYPE_MARKET_DATA_SYNC, payload, request.idempotency_key)


@router.get(MARKET_DATA_BARS, response_model=BarSeriesResponse)
def read_bars(
    bars: InjectedBars,
    symbol: Annotated[str, Query(min_length=1)],
    start_date: date,
    end_date: date,
    columns: ColumnsQuery = None,
) -> BarSeriesResponse:
    frame = bars.get_bar_frame(
        symbol,
        start_date,
        end_date,
        tuple(columns) if columns else PRICE_COLUMNS,
    )
    return BarSeriesResponse.from_frame(symbol, frame)
