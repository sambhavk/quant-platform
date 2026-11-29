"""The symbol universe endpoints (S-8.2).

The exchange adapter normalizes and validates the symbol and builds the vendor
symbol, so no venue rule is written here (R-18, S-6.0).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.config.settings import Settings
from app.constants.endpoints import (
    HTTP_STATUS_CREATED,
    HTTP_STATUS_NO_CONTENT,
    SYMBOL_BY_ID,
    SYMBOL_COVERAGE,
    SYMBOLS,
)
from app.models.api.bar_coverage_response import BarCoverageResponse
from app.models.api.page import Page
from app.models.api.symbol_create_request import SymbolCreateRequest
from app.models.api.symbol_record import SymbolRecord
from app.models.api.symbol_response import SymbolResponse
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
    RegistryContainer,
    get_bar_repository,
    get_calendar_service,
    get_registries,
    get_settings_dependency,
    get_symbol_repository,
)
from app.services.trading_calendar_service import TradingCalendarService

router = APIRouter(tags=["symbols"])

InjectedSymbols = Annotated[SymbolRepository, Depends(get_symbol_repository)]
InjectedRegistries = Annotated[RegistryContainer, Depends(get_registries)]
InjectedSettings = Annotated[Settings, Depends(get_settings_dependency)]
InjectedBars = Annotated[BarRepository, Depends(get_bar_repository)]
InjectedCalendar = Annotated[TradingCalendarService, Depends(get_calendar_service)]
ActiveQuery = Annotated[bool | None, Query()]
SearchQuery = Annotated[str | None, Query(min_length=1)]


@router.get(SYMBOLS, response_model=Page[SymbolResponse])
def list_symbols(
    symbols: InjectedSymbols,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
    is_active: ActiveQuery = None,
    search: SearchQuery = None,
) -> Page[SymbolResponse]:
    records = symbols.list_symbols(limit, offset, is_active, search)
    return paginate(
        [SymbolResponse.from_record(record) for record in records],
        symbols.count_symbols(is_active, search),
        limit,
        offset,
    )


@router.post(SYMBOLS, response_model=SymbolResponse, status_code=HTTP_STATUS_CREATED)
def create_symbol(
    request: SymbolCreateRequest,
    symbols: InjectedSymbols,
    registries: InjectedRegistries,
    settings: InjectedSettings,
) -> SymbolResponse:
    exchange = registries.exchanges.get(request.exchange_key or settings.default_exchange_key)
    vendor_key = request.vendor_key or settings.default_vendor_key
    symbol = exchange.normalize_symbol(request.symbol)
    exchange.validate_symbol(symbol)
    created = symbols.create(
        SymbolRecord(
            symbol=symbol,
            vendor_symbol=request.vendor_symbol or exchange.to_vendor_symbol(symbol, vendor_key),
            exchange_key=exchange.key,
            vendor_key=vendor_key,
            instrument_kind=request.instrument_kind,
            name=request.name,
            listed_on=request.listed_on,
        )
    )
    return SymbolResponse.from_record(created)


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
) -> BarCoverageResponse:
    symbols.get(symbol_id)
    coverage = bars.get_symbol_coverage(symbol_id)
    sessions = (
        calendar.get_trading_days(coverage.first_date, coverage.last_date)
        if coverage.first_date is not None and coverage.last_date is not None
        else []
    )
    return BarCoverageResponse.from_coverage(coverage, sessions)
