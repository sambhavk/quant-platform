"""The hyperparameter search endpoints (S-8.8).

A search run is an immutable record of a measurement, so there is no write
here: confirming a trial creates a model through POST .../fit (S-8.5).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.constants.endpoints import SEARCH_BY_ID, SEARCHES
from app.models.api.page import Page
from app.models.api.search_run_detail_response import SearchRunDetailResponse
from app.models.api.search_run_summary_response import SearchRunSummaryResponse
from app.repositories.search_run_repository import SearchRunRepository
from app.routers.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    LimitQuery,
    OffsetQuery,
    paginate,
)
from app.routers.providers import get_search_run_repository

router = APIRouter(tags=["searches"])

InjectedSearchRuns = Annotated[SearchRunRepository, Depends(get_search_run_repository)]
StrategyVersionQuery = Annotated[int | None, Query(ge=1)]


@router.get(SEARCHES, response_model=Page[SearchRunSummaryResponse])
def list_search_runs(
    search_runs: InjectedSearchRuns,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
    strategy_version_id: StrategyVersionQuery = None,
) -> Page[SearchRunSummaryResponse]:
    records = search_runs.list_search_runs(limit, offset, strategy_version_id)
    return paginate(
        [SearchRunSummaryResponse.from_record(record) for record in records],
        search_runs.count_search_runs(strategy_version_id),
        limit,
        offset,
    )


@router.get(SEARCH_BY_ID, response_model=SearchRunDetailResponse)
def read_search_run(search_run_id: int, search_runs: InjectedSearchRuns) -> SearchRunDetailResponse:
    record = search_runs.get(search_run_id)
    return SearchRunDetailResponse.from_record(record, search_runs.list_trial_views(search_run_id))
