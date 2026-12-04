"""The backtest run endpoints.

A run is enqueued, never executed on the request path, but everything
that can be refused before any compute is refused here: an unknown version, an
untrained ML version and an illegal window.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.constants.endpoints import (
    HTTP_STATUS_ACCEPTED,
    RUN_BY_ID,
    RUN_COMPARE,
    RUN_EQUITY_CURVE,
    RUN_EXPORT,
    RUN_SORT_KEY_CREATED_AT,
    RUN_TRADES,
    RUNS,
    SORTABLE_RUN_KEYS,
)
from app.constants.errors import ERR_VALIDATION
from app.constants.export import (
    CONTENT_DISPOSITION_HEADER,
    CONTENT_DISPOSITION_TEMPLATE,
    DEFAULT_EXPORT_FORMAT,
    EXPORT_DATASETS,
    EXPORT_FILENAME_TEMPLATE,
)
from app.constants.jobs import JOB_TYPE_BACKTEST
from app.constants.market import ORDERED_PERIODS
from app.constants.simulation import (
    COMPARISON_ALIGNMENTS,
    COMPARISON_NORMALIZATIONS,
    COMPARISON_QUERY_ALIGN,
    COMPARISON_QUERY_NORMALIZE,
    DEFAULT_COMPARISON_ALIGN,
    DEFAULT_COMPARISON_NORMALIZE,
    MAX_COMPARISON_RUNS,
)
from app.exceptions.domain_error import DomainError
from app.exceptions.too_many_runs_error import TooManyRunsError
from app.exceptions.trained_model_missing_error import TrainedModelMissingError
from app.exceptions.unsortable_metric_error import UnsortableMetricError
from app.models.api.backtest_submit_request import BacktestSubmitRequest
from app.models.api.bar_quality_response import BarQualityResponse
from app.models.api.equity_curve_response import EquityCurveResponse
from app.models.api.job_accepted_response import JobAcceptedResponse
from app.models.api.page import Page
from app.models.api.run_comparison_response import RunComparisonResponse
from app.models.api.run_detail_response import RunDetailResponse
from app.models.api.run_summary_response import RunSummaryResponse
from app.models.api.trade_response import TradeResponse
from app.repositories.backtest_run_repository import BacktestRunRepository
from app.repositories.job_repository import JobRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.repositories.trained_model_repository import TrainedModelRepository
from app.routers.job_submission import accepted
from app.routers.pagination import (
    DEFAULT_LIMIT,
    DEFAULT_OFFSET,
    LimitQuery,
    OffsetQuery,
    paginate,
)
from app.routers.providers import (
    RegistryContainer,
    get_bar_quality_service,
    get_job_repository,
    get_registries,
    get_run_comparison_builder,
    get_run_repository,
    get_run_window_resolver,
    get_strategy_read_repository,
    get_symbol_usage_recorder,
    get_trained_model_repository,
)
from app.routers.run_export import DATASET_BUILDERS
from app.services.bar_quality_service import BarQualityService
from app.services.run_comparison_builder import RunComparisonBuilder
from app.services.run_window_resolver import RunWindowResolver
from app.services.symbol_usage_recorder import SymbolUsageRecorder

router = APIRouter(tags=["runs"])

InjectedRuns = Annotated[BacktestRunRepository, Depends(get_run_repository)]
InjectedJobs = Annotated[JobRepository, Depends(get_job_repository)]
InjectedStrategies = Annotated[StrategyReadRepository, Depends(get_strategy_read_repository)]
InjectedTrainedModels = Annotated[TrainedModelRepository, Depends(get_trained_model_repository)]
InjectedRegistries = Annotated[RegistryContainer, Depends(get_registries)]
InjectedWindows = Annotated[RunWindowResolver, Depends(get_run_window_resolver)]
InjectedUsage = Annotated[SymbolUsageRecorder, Depends(get_symbol_usage_recorder)]
InjectedComparisons = Annotated[RunComparisonBuilder, Depends(get_run_comparison_builder)]
InjectedBarQuality = Annotated[BarQualityService, Depends(get_bar_quality_service)]
StrategyQuery = Annotated[int | None, Query(ge=1)]
PeriodQuery = Annotated[str | None, Query(min_length=1)]
OrderByQuery = Annotated[str, Query(min_length=1)]
ALLOWED_DETAIL = "allowed"
RunIdsQuery = Annotated[list[int], Query(min_length=2)]
AlignQuery = Annotated[str, Query(min_length=1)]
NormalizeQuery = Annotated[str, Query(min_length=1)]
DatasetQuery = Annotated[str, Query(min_length=1)]


@router.post(RUNS, response_model=JobAcceptedResponse, status_code=HTTP_STATUS_ACCEPTED)
def submit_run(
    request: BacktestSubmitRequest,
    strategies: InjectedStrategies,
    registries: InjectedRegistries,
    trained_models: InjectedTrainedModels,
    windows: InjectedWindows,
    usage: InjectedUsage,
    jobs: InjectedJobs,
) -> JobAcceptedResponse:
    """The windows are resolved here and discarded: a request the worker would
    refuse must be refused now, while there is still an HTTP response to put
    the reason in."""
    view = strategies.get_version_view(request.strategy_version_id)
    windows.resolve(view, request)
    requires_training = registries.strategy_kinds.get(view.kind).requires_training
    if requires_training and trained_models.active_for_version(view.strategy_version_id) is None:
        raise TrainedModelMissingError(details={"strategy_version_id": view.strategy_version_id})
    # Last, so a submission that was refused does not count as working with
    # the ticker - which is the order the fetch plan records it in too.
    usage.record_by_id(view.symbol_id)
    return accepted(jobs, JOB_TYPE_BACKTEST, request.to_backtest_request(), request.idempotency_key)


@router.get(RUNS, response_model=Page[RunSummaryResponse])
def list_runs(
    runs: InjectedRuns,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
    strategy_id: StrategyQuery = None,
    period: PeriodQuery = None,
    order_by: OrderByQuery = RUN_SORT_KEY_CREATED_AT,
) -> Page[RunSummaryResponse]:
    if order_by not in SORTABLE_RUN_KEYS:
        raise UnsortableMetricError(
            details={"order_by": order_by, "sortable_keys": list(SORTABLE_RUN_KEYS)}
        )
    if period is not None and period not in ORDERED_PERIODS:
        raise DomainError(
            ERR_VALIDATION, details={"period": period, "periods": list(ORDERED_PERIODS)}
        )
    rows = runs.list_runs(limit, offset, strategy_id, period, order_by)
    return paginate(
        [RunSummaryResponse.from_row(row) for row in rows],
        runs.count_runs(strategy_id, period),
        limit,
        offset,
    )


@router.get(RUN_COMPARE, response_model=RunComparisonResponse)
def compare_runs(
    run_ids: RunIdsQuery,
    runs: InjectedRuns,
    comparisons: InjectedComparisons,
    align: AlignQuery = DEFAULT_COMPARISON_ALIGN,
    normalize: NormalizeQuery = DEFAULT_COMPARISON_NORMALIZE,
) -> RunComparisonResponse:
    """Session ordinals and index 100 by default, which is what the Compare
    screen draws: the runs cover different ranges and may be on different
    tickers."""
    if len(run_ids) > MAX_COMPARISON_RUNS:
        raise TooManyRunsError(
            details={"run_ids": len(run_ids), "max_comparison_runs": MAX_COMPARISON_RUNS}
        )
    _assert_choice(align, COMPARISON_ALIGNMENTS, COMPARISON_QUERY_ALIGN)
    _assert_choice(normalize, COMPARISON_NORMALIZATIONS, COMPARISON_QUERY_NORMALIZE)
    rows = runs.get_many(tuple(run_ids))
    curves = {row.id or 0: runs.get_equity_curve(row.id or 0) for row in rows}
    return comparisons.build(rows, curves, align, normalize)


def _assert_choice(value: str, allowed: tuple[str, ...], field: str) -> None:
    """One refusal for every closed set a query string can name, so a typo
    answers with the field and the values rather than with a 500."""
    if value not in allowed:
        raise DomainError(ERR_VALIDATION, details={field: value, ALLOWED_DETAIL: list(allowed)})


@router.get(RUN_BY_ID, response_model=RunDetailResponse)
def read_run(
    run_id: int,
    runs: InjectedRuns,
    strategies: InjectedStrategies,
    bar_quality: InjectedBarQuality,
) -> RunDetailResponse:
    """The window's bar quality is counted here rather than read off the row:
    `is_filled` is written per bar and was never carried into a run, so the
    only honest figure is the one the stored bars support now. A
    row with no symbol on it - never written by the orchestrator - has no
    window to count."""
    row = runs.get(run_id)
    view = strategies.get_version_view(row.strategy_version_id)
    quality = (
        bar_quality.for_window(row.symbol, row.start_date, row.end_date)
        if row.symbol is not None
        else None
    )
    return RunDetailResponse.from_row(
        row,
        view.resolved_parameters,
        BarQualityResponse.from_quality(quality) if quality is not None else None,
    )


@router.get(RUN_EQUITY_CURVE, response_model=EquityCurveResponse)
def read_equity_curve(run_id: int, runs: InjectedRuns) -> EquityCurveResponse:
    runs.get(run_id)
    return EquityCurveResponse.from_points(runs.get_equity_curve(run_id))


@router.get(RUN_TRADES, response_model=Page[TradeResponse])
def list_run_trades(
    run_id: int,
    runs: InjectedRuns,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
) -> Page[TradeResponse]:
    runs.get(run_id)
    trades = runs.list_trades(run_id, limit, offset)
    return paginate(
        [TradeResponse.from_row(trade) for trade in trades],
        runs.count_trades(run_id),
        limit,
        offset,
    )


@router.get(RUN_EXPORT)
def export_run(
    run_id: int,
    runs: InjectedRuns,
    registries: InjectedRegistries,
    dataset: DatasetQuery = EXPORT_DATASETS[0],
    export_format: Annotated[str, Query(min_length=1, alias="format")] = DEFAULT_EXPORT_FORMAT,
) -> StreamingResponse:
    """The format is a registry key, so a Parquet or Excel export is one new
    exporter and no change here."""
    builder = DATASET_BUILDERS.get(dataset)
    if builder is None:
        raise DomainError(
            ERR_VALIDATION, details={"dataset": dataset, "datasets": list(EXPORT_DATASETS)}
        )
    exporter = registries.result_exporters.get(export_format)
    row = runs.get(run_id)
    filename = EXPORT_FILENAME_TEMPLATE.format(
        run_id=run_id, dataset=dataset, extension=exporter.file_extension
    )
    return StreamingResponse(
        exporter.stream(builder(row, runs)),
        media_type=exporter.media_type,
        headers={
            CONTENT_DISPOSITION_HEADER: CONTENT_DISPOSITION_TEMPLATE.format(filename=filename)
        },
    )
