"""The backtest run endpoints (S-8.6).

A run is enqueued, never executed on the request path (R-12), but everything
that can be refused before any compute is refused here: an unknown version, an
untrained ML version and an illegal window (AC-ml-3, AC-leak-3, AC-leak-4).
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
from app.constants.simulation import MAX_COMPARISON_RUNS
from app.exceptions.domain_error import DomainError
from app.exceptions.too_many_runs_error import TooManyRunsError
from app.exceptions.trained_model_missing_error import TrainedModelMissingError
from app.exceptions.unsortable_metric_error import UnsortableMetricError
from app.models.api.backtest_submit_request import BacktestSubmitRequest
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
    get_job_repository,
    get_registries,
    get_run_repository,
    get_strategy_read_repository,
    get_trained_model_repository,
    get_window_validator,
)
from app.routers.run_export import DATASET_BUILDERS
from app.services.window_validator import WindowValidator

router = APIRouter(tags=["runs"])

InjectedRuns = Annotated[BacktestRunRepository, Depends(get_run_repository)]
InjectedJobs = Annotated[JobRepository, Depends(get_job_repository)]
InjectedStrategies = Annotated[StrategyReadRepository, Depends(get_strategy_read_repository)]
InjectedTrainedModels = Annotated[TrainedModelRepository, Depends(get_trained_model_repository)]
InjectedRegistries = Annotated[RegistryContainer, Depends(get_registries)]
InjectedWindows = Annotated[WindowValidator, Depends(get_window_validator)]
StrategyQuery = Annotated[int | None, Query(ge=1)]
PeriodQuery = Annotated[str | None, Query(min_length=1)]
OrderByQuery = Annotated[str, Query(min_length=1)]
RunIdsQuery = Annotated[list[int], Query(min_length=2)]
DatasetQuery = Annotated[str, Query(min_length=1)]


@router.post(RUNS, response_model=JobAcceptedResponse, status_code=HTTP_STATUS_ACCEPTED)
def submit_run(
    request: BacktestSubmitRequest,
    strategies: InjectedStrategies,
    registries: InjectedRegistries,
    trained_models: InjectedTrainedModels,
    windows: InjectedWindows,
    jobs: InjectedJobs,
) -> JobAcceptedResponse:
    view = strategies.get_version_view(request.strategy_version_id)
    requires_training = registries.strategy_kinds.get(view.kind).requires_training
    if requires_training and view.has_stored_periods:
        windows.validate_test_window(
            view.period_set(request.test_start, request.test_end), view.exchange_key
        )
    else:
        windows.validate_standalone_window(request.test_start, request.test_end, view.exchange_key)
    if requires_training and trained_models.active_for_version(view.strategy_version_id) is None:
        raise TrainedModelMissingError(details={"strategy_version_id": view.strategy_version_id})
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
def compare_runs(run_ids: RunIdsQuery, runs: InjectedRuns) -> RunComparisonResponse:
    if len(run_ids) > MAX_COMPARISON_RUNS:
        raise TooManyRunsError(
            details={"run_ids": len(run_ids), "max_comparison_runs": MAX_COMPARISON_RUNS}
        )
    rows = runs.get_many(tuple(run_ids))
    curves = {row.id or 0: runs.get_equity_curve(row.id or 0) for row in rows}
    return RunComparisonResponse.from_runs(rows, curves)


@router.get(RUN_BY_ID, response_model=RunDetailResponse)
def read_run(run_id: int, runs: InjectedRuns, strategies: InjectedStrategies) -> RunDetailResponse:
    row = runs.get(run_id)
    view = strategies.get_version_view(row.strategy_version_id)
    return RunDetailResponse.from_row(row, view.resolved_parameters)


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
    exporter and no change here (S-24.16)."""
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
