"""The stored indicator registry over HTTP (S-25.2 G-1).

Separate from catalog_router, which stays one row per registry over the code
level definitions. An indicator's configuration is database state - a version
number, an active flag, who is pinned to it - and folding that into the
catalog serializer would break what keeps that module free of per-entity
queries.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.constants.endpoints import (
    HTTP_STATUS_CREATED,
    HTTP_STATUS_NO_CONTENT,
    INDICATOR_BY_KEY,
    INDICATOR_STRATEGIES,
    INDICATOR_VERSION_BY_NUMBER,
    INDICATOR_VERSIONS,
    INDICATORS,
)
from app.models.api.indicator_config_create_request import IndicatorConfigCreateRequest
from app.models.api.indicator_config_response import IndicatorConfigResponse
from app.models.api.indicator_detail_response import IndicatorDetailResponse
from app.models.api.indicator_registry_entry_response import IndicatorRegistryEntryResponse
from app.models.api.indicator_usage_response import IndicatorUsageResponse
from app.models.api.page import Page
from app.routers.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    LimitQuery,
    OffsetQuery,
    paginate,
    slice_in_memory,
)
from app.routers.providers import get_indicator_registry_service
from app.services.indicator_registry_service import IndicatorRegistryService

router = APIRouter(tags=["indicators"])

InjectedRegistry = Annotated[IndicatorRegistryService, Depends(get_indicator_registry_service)]


@router.get(INDICATORS, response_model=Page[IndicatorRegistryEntryResponse])
def list_indicators(
    indicators: InjectedRegistry,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
) -> Page[IndicatorRegistryEntryResponse]:
    entries = indicators.list_registry()
    page, total = slice_in_memory(entries, limit, offset)
    return paginate(list(page), total, limit, offset)


@router.get(INDICATOR_BY_KEY, response_model=IndicatorDetailResponse)
def read_indicator(indicator_key: str, indicators: InjectedRegistry) -> IndicatorDetailResponse:
    return indicators.read_indicator(indicator_key)


@router.get(INDICATOR_VERSIONS, response_model=Page[IndicatorConfigResponse])
def list_indicator_versions(
    indicator_key: str,
    indicators: InjectedRegistry,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
) -> Page[IndicatorConfigResponse]:
    versions = indicators.list_versions(indicator_key)
    page, total = slice_in_memory(versions, limit, offset)
    return paginate(list(page), total, limit, offset)


@router.post(
    INDICATOR_VERSIONS, response_model=IndicatorConfigResponse, status_code=HTTP_STATUS_CREATED
)
def create_indicator_version(
    indicator_key: str,
    request: IndicatorConfigCreateRequest,
    indicators: InjectedRegistry,
) -> IndicatorConfigResponse:
    """Saves the next version number and makes it active. Strategy versions
    pinned to an older configuration do not move, which is why nothing here
    updates a row."""
    return indicators.create_version(indicator_key, request)


@router.delete(INDICATOR_VERSION_BY_NUMBER, status_code=HTTP_STATUS_NO_CONTENT)
def delete_indicator_version(
    indicator_key: str, version_number: int, indicators: InjectedRegistry
) -> Response:
    indicators.delete_version(indicator_key, version_number)
    return Response(status_code=HTTP_STATUS_NO_CONTENT)


@router.get(INDICATOR_STRATEGIES, response_model=Page[IndicatorUsageResponse])
def list_indicator_strategies(
    indicator_key: str,
    indicators: InjectedRegistry,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
) -> Page[IndicatorUsageResponse]:
    usages = indicators.list_usages(indicator_key)
    page, total = slice_in_memory(usages, limit, offset)
    return paginate(list(page), total, limit, offset)
