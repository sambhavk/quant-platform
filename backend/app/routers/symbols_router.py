"""The symbol universe endpoints.

The exchange adapter normalizes and validates the symbol and builds the vendor
symbol, so no venue rule is written here.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.constants.endpoints import (
    HTTP_STATUS_NO_CONTENT,
    SYMBOL_BY_ID,
    SYMBOL_COVERAGE,
    SYMBOL_RESOLVE,
    SYMBOLS,
)
from app.models.api.bar_coverage_response import BarCoverageResponse
from app.models.api.page import Page
from app.models.api.symbol_resolve_request import SymbolResolveRequest
from app.models.api.symbol_response import SymbolResponse
from app.models.api.symbol_summary_response import SymbolSummaryResponse
from app.repositories.bar_adjustment_span_repository import BarAdjustmentSpanRepository
from app.repositories.bar_repository import BarRepository
from app.repositories.symbol_repository import SymbolRepository
from app.routers.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    LimitQuery,
    OffsetQuery,
    paginate,
)
from app.routers.providers import (
    get_adjustment_span_repository,
    get_bar_repository,
    get_calendar_service,
    get_symbol_list_service,
    get_symbol_repository,
    get_symbol_resolution_service,
)
from app.services.symbol_list_service import SymbolListService
from app.services.symbol_resolution_service import SymbolResolutionService
from app.services.trading_calendar_service import TradingCalendarService

router = APIRouter(tags=["symbols"])

InjectedSymbols = Annotated[SymbolRepository, Depends(get_symbol_repository)]
InjectedResolution = Annotated[SymbolResolutionService, Depends(get_symbol_resolution_service)]
InjectedListing = Annotated[SymbolListService, Depends(get_symbol_list_service)]
InjectedBars = Annotated[BarRepository, Depends(get_bar_repository)]
InjectedCalendar = Annotated[TradingCalendarService, Depends(get_calendar_service)]
InjectedAdjustmentSpans = Annotated[
    BarAdjustmentSpanRepository, Depends(get_adjustment_span_repository)
]
ActiveQuery = Annotated[bool | None, Query()]
SearchQuery = Annotated[str | None, Query(min_length=1)]


@router.get(SYMBOLS, response_model=Page[SymbolSummaryResponse])
def list_symbols(
    listing: InjectedListing,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
    is_active: ActiveQuery = None,
    search: SearchQuery = None,
) -> Page[SymbolSummaryResponse]:
    """Every column the Tickers table prints, in a fixed number of reads: the
    stored span, how many strategies reference the ticker and when it was last
    worked with used to be one request per row."""
    return paginate(
        list(listing.list_rows(limit, offset, is_active, search)),
        listing.count_rows(is_active, search),
        limit,
        offset,
    )


@router.post(SYMBOL_RESOLVE, response_model=SymbolResponse)
def resolve_symbol(request: SymbolResolveRequest, resolution: InjectedResolution) -> SymbolResponse:
    """Idempotent on purpose, which is why it answers 200 and not 201: the
    screens call it on every first use of a ticker, and a ticker already in the
    universe is returned as it stands. POST /api/symbols is retired - the
    locked UI has no add form, and one state with two creators is two ways to
    get it wrong."""
    return SymbolResponse.from_record(resolution.resolve(request, date.today()))


@router.delete(SYMBOL_BY_ID, status_code=HTTP_STATUS_NO_CONTENT)
def delete_symbol(symbol_id: int, symbols: InjectedSymbols) -> Response:
    symbols.delete(symbol_id)
    return Response(status_code=HTTP_STATUS_NO_CONTENT)


@router.get(SYMBOL_COVERAGE, response_model=BarCoverageResponse)
def read_symbol_coverage(
    symbol_id: int,
    symbols: InjectedSymbols,
    bars: InjectedBars,
    calendar: InjectedCalendar,
    spans: InjectedAdjustmentSpans,
) -> BarCoverageResponse:
    """The span, how much of it is carried rather than fetched, and the
    provenance of the last fetch (defects A1, A3). The discontinuity count is
    read only when a span was recorded at all, so a symbol fetched before the
    span table existed reports no provenance instead of a clean one."""
    symbols.get(symbol_id)
    coverage = bars.get_symbol_coverage(symbol_id)
    sessions = (
        calendar.get_trading_days(coverage.first_date, coverage.last_date)
        if coverage.first_date is not None and coverage.last_date is not None
        else []
    )
    latest_span = spans.get_latest_span(symbol_id)
    return BarCoverageResponse.from_coverage(
        coverage,
        sessions,
        latest_span,
        spans.count_discontinuous_spans(symbol_id) if latest_span is not None else None,
    )
