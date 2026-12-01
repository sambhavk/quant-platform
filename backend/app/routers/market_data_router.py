"""The market-data endpoints (S-8.2).

Both syncs enqueue a job and return 202: an explicit, whole-universe fetch does
not belong on the request path (R-12). The repeated idempotency rule lives in
the job repository, so a repeated key returns the job that is already running.

Reading bars is the exception, and a deliberate one: a read asks for exactly
one span of one symbol, and refusing it because nobody has fetched that span
yet would stop the work the read exists to serve. It fetches what is missing
first (BarCoverageService).
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.constants.endpoints import (
    HTTP_STATUS_ACCEPTED,
    HTTP_STATUS_NO_CONTENT,
    MARKET_DATA_BARS,
    MARKET_DATA_CALENDAR_SYNC,
    MARKET_DATA_PERIODS,
    MARKET_DATA_PLAN,
    MARKET_DATA_SYNC,
)
from app.constants.jobs import JOB_TYPE_BAR_FETCH
from app.constants.market import PRICE_COLUMNS
from app.models.api.bar_fetch_payload import BarFetchPayload
from app.models.api.bar_fetch_plan_request import BarFetchPlanRequest
from app.models.api.bar_fetch_plan_response import BarFetchPlanResponse
from app.models.api.bar_series_response import BarSeriesResponse
from app.models.api.calendar_sync_request import CalendarSyncRequest
from app.models.api.job_accepted_response import JobAcceptedResponse
from app.models.api.market_data_sync_request import MarketDataSyncRequest
from app.models.api.period_set_request import PeriodSetRequest
from app.models.api.period_set_response import PeriodSetResponse
from app.repositories.bar_repository import BarRepository
from app.repositories.job_repository import JobRepository
from app.repositories.symbol_repository import SymbolRepository
from app.routers.job_submission import accepted
from app.routers.providers import (
    get_bar_coverage,
    get_bar_fetch_planner,
    get_bar_repository,
    get_bar_storage_service,
    get_job_repository,
    get_period_set_planner,
    get_symbol_repository,
)
from app.services.bar_coverage import BarCoverage
from app.services.bar_fetch_planner import BarFetchPlanner
from app.services.bar_storage_service import BarStorageService
from app.services.period_set_planner import PeriodSetPlanner

router = APIRouter(tags=["market-data"])

InjectedJobs = Annotated[JobRepository, Depends(get_job_repository)]
InjectedSymbols = Annotated[SymbolRepository, Depends(get_symbol_repository)]
InjectedBarStorage = Annotated[BarStorageService, Depends(get_bar_storage_service)]
InjectedBars = Annotated[BarRepository, Depends(get_bar_repository)]
InjectedPlanner = Annotated[BarFetchPlanner, Depends(get_bar_fetch_planner)]
InjectedPeriods = Annotated[PeriodSetPlanner, Depends(get_period_set_planner)]
InjectedCoverage = Annotated[BarCoverage, Depends(get_bar_coverage)]
ColumnsQuery = Annotated[list[str] | None, Query()]


@router.post(
    MARKET_DATA_CALENDAR_SYNC,
    response_model=JobAcceptedResponse,
    status_code=HTTP_STATUS_ACCEPTED,
)
def sync_calendar(request: CalendarSyncRequest, jobs: InjectedJobs) -> JobAcceptedResponse:
    payload = BarFetchPayload(
        start_date=request.start_date, end_date=request.end_date, sync_calendar=True
    )
    return accepted(jobs, JOB_TYPE_BAR_FETCH, payload, None)


@router.post(MARKET_DATA_SYNC, response_model=JobAcceptedResponse, status_code=HTTP_STATUS_ACCEPTED)
def sync_market_data(
    request: MarketDataSyncRequest, jobs: InjectedJobs, symbols: InjectedSymbols
) -> JobAcceptedResponse:
    for symbol_id in request.symbol_ids:
        symbols.get(symbol_id)
    payload = BarFetchPayload(
        start_date=request.start_date,
        end_date=request.end_date,
        symbol_ids=request.symbol_ids,
        sync_calendar=False,
    )
    return accepted(jobs, JOB_TYPE_BAR_FETCH, payload, request.idempotency_key)


@router.post(MARKET_DATA_PLAN, response_model=BarFetchPlanResponse)
def plan_bar_fetch(request: BarFetchPlanRequest, planner: InjectedPlanner) -> BarFetchPlanResponse:
    """The preflight the plot and both run forms read before they enqueue
    anything: how far back the warmup reaches, how much of that span is stored
    and whether a fetch is needed at all (S-25.2 G-2). Synchronous because it
    touches no vendor - only the stored calendar and the stored bars."""
    return planner.plan(request)


@router.post(MARKET_DATA_PERIODS, response_model=PeriodSetResponse)
def plan_periods(request: PeriodSetRequest, periods: InjectedPeriods) -> PeriodSetResponse:
    """The train/validate/test split the Periods tab draws to scale, with the
    purge gaps taken out (S-25.2 G-4). Validated before it is returned, so a
    split drawn here is one the version-create path accepts."""
    return periods.plan(request)


@router.delete(MARKET_DATA_BARS, status_code=HTTP_STATUS_NO_CONTENT)
def delete_bars(
    storage: InjectedBarStorage, symbol: Annotated[str, Query(min_length=1)]
) -> Response:
    """Refused while any strategy references the ticker (S-25.2 G-6). The
    service resolves, checks and deletes as one step, because a check scoped
    to one symbol row and a delete matched on the ticker alone would not be
    about the same row."""
    storage.delete_bars(symbol)
    return Response(status_code=HTTP_STATUS_NO_CONTENT)


@router.get(MARKET_DATA_BARS, response_model=BarSeriesResponse)
def read_bars(
    bars: InjectedBars,
    coverage: InjectedCoverage,
    symbol: Annotated[str, Query(min_length=1)],
    start_date: date,
    end_date: date,
    columns: ColumnsQuery = None,
) -> BarSeriesResponse:
    """The span is fetched and kept if it is not stored yet, so a plot of a
    year nobody has opened before draws that year instead of drawing short."""
    coverage.ensure_covered(symbol, start_date, end_date)
    frame = bars.get_bar_frame(
        symbol,
        start_date,
        end_date,
        tuple(columns) if columns else PRICE_COLUMNS,
    )
    return BarSeriesResponse.from_frame(symbol, frame)
