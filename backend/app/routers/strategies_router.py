"""The strategy and version endpoints (S-8.5, S-9.3, S-9.5).

Creating a version is synchronous because resolution is pure and in memory
(S-8.5); training is two jobs with a human decision between them (D-15), so
the search and the fit endpoints enqueue and answer 202.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.constants.endpoints import (
    HTTP_STATUS_ACCEPTED,
    HTTP_STATUS_CREATED,
    STRATEGIES,
    STRATEGY_ARCHIVE,
    STRATEGY_BY_ID,
    STRATEGY_VERSION_FIT,
    STRATEGY_VERSION_MODEL,
    STRATEGY_VERSION_SEARCH,
    STRATEGY_VERSIONS,
)
from app.constants.jobs import JOB_TYPE_HYPERPARAMETER_SEARCH, JOB_TYPE_MODEL_FIT
from app.exceptions.ambiguous_fit_source_error import AmbiguousFitSourceError
from app.exceptions.search_run_version_mismatch_error import SearchRunVersionMismatchError
from app.exceptions.strategy_version_not_found_error import StrategyVersionNotFoundError
from app.exceptions.trained_model_missing_error import TrainedModelMissingError
from app.exceptions.training_not_applicable_error import TrainingNotApplicableError
from app.exceptions.trial_not_in_search_error import TrialNotInSearchError
from app.exceptions.validation_period_required_error import ValidationPeriodRequiredError
from app.models.api.job_accepted_response import JobAcceptedResponse
from app.models.api.job_payloads import HyperparameterSearchPayload, ModelFitPayload
from app.models.api.page import Page
from app.models.api.search_request import SearchRequest
from app.models.api.strategy_create_request import StrategyCreateRequest
from app.models.api.strategy_detail_response import StrategyDetailResponse
from app.models.api.strategy_response import StrategyResponse
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_create_request import StrategyVersionCreateRequest
from app.models.api.strategy_version_response import StrategyVersionResponse
from app.models.api.strategy_version_summary import StrategyVersionSummary
from app.models.api.strategy_version_view import StrategyVersionView
from app.models.api.trained_model_response import TrainedModelResponse
from app.models.api.version_fit_request import VersionFitRequest
from app.repositories.job_repository import JobRepository
from app.repositories.search_run_repository import SearchRunRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.repositories.strategy_write_repository import StrategyWriteRepository
from app.repositories.symbol_repository import SymbolRepository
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
    get_indicator_parameter_resolver,
    get_job_repository,
    get_label_parameter_resolver,
    get_learner_parameter_resolver,
    get_registries,
    get_search_run_repository,
    get_strategy_read_repository,
    get_strategy_write_repository,
    get_symbol_repository,
    get_trained_model_repository,
    get_window_validator,
)
from app.routers.strategy_version_assembler import (
    StrategyVersionAssembler,
    VersionDraft,
    VersionPeriods,
)
from app.services.parameter_resolver import ParameterResolver
from app.services.window_validator import WindowValidator

router = APIRouter(tags=["strategies"])

InjectedStrategyReads = Annotated[StrategyReadRepository, Depends(get_strategy_read_repository)]
InjectedStrategies = Annotated[StrategyWriteRepository, Depends(get_strategy_write_repository)]
InjectedSymbols = Annotated[SymbolRepository, Depends(get_symbol_repository)]
InjectedRegistries = Annotated[RegistryContainer, Depends(get_registries)]
InjectedJobs = Annotated[JobRepository, Depends(get_job_repository)]
InjectedTrainedModels = Annotated[TrainedModelRepository, Depends(get_trained_model_repository)]
InjectedSearchRuns = Annotated[SearchRunRepository, Depends(get_search_run_repository)]
InjectedWindows = Annotated[WindowValidator, Depends(get_window_validator)]
InjectedIndicatorResolver = Annotated[ParameterResolver, Depends(get_indicator_parameter_resolver)]
InjectedLearnerResolver = Annotated[ParameterResolver, Depends(get_learner_parameter_resolver)]
InjectedLabelResolver = Annotated[ParameterResolver, Depends(get_label_parameter_resolver)]
KindQuery = Annotated[str | None, Query(min_length=1)]


def _assembler(
    kind: str,
    registries: RegistryContainer,
    indicator_resolver: ParameterResolver,
    learner_resolver: ParameterResolver,
    label_resolver: ParameterResolver,
    windows: WindowValidator,
) -> StrategyVersionAssembler:
    """The kind's registered definition owns its config model and whether it
    is trained, so neither is written here (S-24.11)."""
    definition = registries.strategy_kinds.get(kind)
    return StrategyVersionAssembler(
        config_model=definition.config_model,
        requires_training=definition.requires_training,
        indicator_resolver=indicator_resolver,
        learner_resolver=learner_resolver,
        label_resolver=label_resolver,
        window_validator=windows,
    )


def _version_summary(
    draft: VersionDraft, seed: int, periods: VersionPeriods
) -> StrategyVersionSummary:
    return StrategyVersionSummary(
        config=draft.config,
        resolved_parameters=draft.resolved_parameters,
        seed=seed,
        allow_short=draft.allow_short,
        training_start=periods.training_start,
        training_end=periods.training_end,
        validation_start=periods.validation_start,
        validation_end=periods.validation_end,
    )


def _required_version_view(
    strategy_reads: StrategyReadRepository, strategy_id: int, version_id: int
) -> StrategyVersionView:
    """A version read through a strategy that does not own it is not found,
    rather than silently answering for another strategy."""
    view: StrategyVersionView = strategy_reads.get_version_view(version_id)
    if view.strategy_id != strategy_id:
        raise StrategyVersionNotFoundError(
            details={"strategy_id": strategy_id, "strategy_version_id": version_id}
        )
    return view


def _assert_trainable(view: StrategyVersionView, registries: RegistryContainer) -> None:
    if not registries.strategy_kinds.get(view.kind).requires_training:
        raise TrainingNotApplicableError(
            details={"strategy_version_id": view.strategy_version_id, "kind": view.kind}
        )


@router.get(STRATEGIES, response_model=Page[StrategyResponse])
def list_strategies(
    strategies: InjectedStrategies,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
    kind: KindQuery = None,
    include_archived: bool = False,
) -> Page[StrategyResponse]:
    rows = strategies.list_strategies(limit, offset, kind, include_archived)
    return paginate(
        [StrategyResponse.from_summary(row) for row in rows],
        strategies.count_strategies(kind, include_archived),
        limit,
        offset,
    )


@router.post(STRATEGIES, response_model=StrategyResponse, status_code=HTTP_STATUS_CREATED)
def create_strategy(
    request: StrategyCreateRequest,
    strategies: InjectedStrategies,
    symbols: InjectedSymbols,
    registries: InjectedRegistries,
    windows: InjectedWindows,
    indicator_resolver: InjectedIndicatorResolver,
    learner_resolver: InjectedLearnerResolver,
    label_resolver: InjectedLabelResolver,
) -> StrategyResponse:
    symbol = symbols.get(request.symbol_id)
    periods = VersionPeriods(
        training_start=request.training_start,
        training_end=request.training_end,
        validation_start=request.validation_start,
        validation_end=request.validation_end,
    )
    draft = _assembler(
        request.kind, registries, indicator_resolver, learner_resolver, label_resolver, windows
    ).assemble(
        request.config, request.parameter_choices, request.allow_short, periods, symbol.exchange_key
    )
    saved = strategies.create_with_first_version(
        StrategySummary(
            name=request.name,
            kind=request.kind,
            symbol_id=request.symbol_id,
            description=request.description,
        ),
        _version_summary(draft, request.seed, periods),
    )
    return StrategyResponse.from_summary(strategies.get_with_versions(saved.id or 0))


@router.get(STRATEGY_BY_ID, response_model=StrategyDetailResponse)
def read_strategy(strategy_id: int, strategies: InjectedStrategies) -> StrategyDetailResponse:
    return StrategyDetailResponse.from_summary(strategies.get_with_versions(strategy_id))


@router.get(STRATEGY_VERSIONS, response_model=Page[StrategyVersionResponse])
def list_strategy_versions(
    strategy_id: int,
    strategies: InjectedStrategies,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
) -> Page[StrategyVersionResponse]:
    versions = strategies.list_versions(strategy_id, limit, offset)
    return paginate(
        [StrategyVersionResponse.from_summary(version) for version in versions],
        strategies.count_versions(strategy_id),
        limit,
        offset,
    )


@router.post(
    STRATEGY_VERSIONS, response_model=StrategyVersionResponse, status_code=HTTP_STATUS_CREATED
)
def create_strategy_version(
    strategy_id: int,
    request: StrategyVersionCreateRequest,
    strategies: InjectedStrategies,
    symbols: InjectedSymbols,
    registries: InjectedRegistries,
    windows: InjectedWindows,
    indicator_resolver: InjectedIndicatorResolver,
    learner_resolver: InjectedLearnerResolver,
    label_resolver: InjectedLabelResolver,
) -> StrategyVersionResponse:
    """The kind and the symbol belong to the strategy, so a version body
    carries neither: a version that could change either would not be a
    version of the same strategy (R-9)."""
    strategy = strategies.get_with_versions(strategy_id)
    symbol = symbols.get(strategy.symbol_id)
    periods = VersionPeriods(
        training_start=request.training_start,
        training_end=request.training_end,
        validation_start=request.validation_start,
        validation_end=request.validation_end,
    )
    draft = _assembler(
        strategy.kind, registries, indicator_resolver, learner_resolver, label_resolver, windows
    ).assemble(
        request.config, request.parameter_choices, request.allow_short, periods, symbol.exchange_key
    )
    version = strategies.add_version(strategy_id, _version_summary(draft, request.seed, periods))
    return StrategyVersionResponse.from_summary(version)


@router.post(STRATEGY_ARCHIVE, response_model=StrategyResponse)
def archive_strategy(strategy_id: int, strategies: InjectedStrategies) -> StrategyResponse:
    return StrategyResponse.from_summary(strategies.archive(strategy_id))


@router.post(
    STRATEGY_VERSION_SEARCH, response_model=JobAcceptedResponse, status_code=HTTP_STATUS_ACCEPTED
)
def start_hyperparameter_search(
    strategy_id: int,
    version_id: int,
    request: SearchRequest,
    strategy_reads: InjectedStrategyReads,
    registries: InjectedRegistries,
    jobs: InjectedJobs,
) -> JobAcceptedResponse:
    """One Train action; the family's registered method decides whether there
    is anything to search, so no branch here distinguishes a family with no
    hyperparameters (S-6.23.4, AC-hps-9)."""
    view = _required_version_view(strategy_reads, strategy_id, version_id)
    _assert_trainable(view, registries)
    if view.validation_start is None or view.validation_end is None:
        raise ValidationPeriodRequiredError(details={"strategy_version_id": version_id})
    payload = HyperparameterSearchPayload(
        strategy_version_id=version_id, objective_key=request.objective_key
    )
    return accepted(jobs, JOB_TYPE_HYPERPARAMETER_SEARCH, payload, request.idempotency_key)


@router.post(
    STRATEGY_VERSION_FIT, response_model=JobAcceptedResponse, status_code=HTTP_STATUS_ACCEPTED
)
def start_model_fit(
    strategy_id: int,
    version_id: int,
    request: VersionFitRequest,
    strategy_reads: InjectedStrategyReads,
    registries: InjectedRegistries,
    search_runs: InjectedSearchRuns,
    jobs: InjectedJobs,
) -> JobAcceptedResponse:
    view = _required_version_view(strategy_reads, strategy_id, version_id)
    _assert_trainable(view, registries)
    _assert_one_fit_source(request, view, search_runs)
    payload = ModelFitPayload(
        strategy_version_id=version_id,
        search_run_id=request.search_run_id,
        trial_id=request.trial_id,
        hyperparameters=(
            {name: choice.value for name, choice in request.hyperparameters.items()}
            if request.hyperparameters is not None
            else None
        ),
    )
    return accepted(jobs, JOB_TYPE_MODEL_FIT, payload, request.idempotency_key)


def _assert_one_fit_source(
    request: VersionFitRequest,
    view: StrategyVersionView,
    search_runs: SearchRunRepository,
) -> None:
    """The same rule the fit service applies, applied before the job is
    enqueued: a request that cannot be fitted must be refused at the API
    rather than as a failed job (AC-hps-7)."""
    has_trial = request.trial_id is not None
    has_explicit = request.hyperparameters is not None
    if has_trial == has_explicit:
        raise AmbiguousFitSourceError(
            details={"trial_id": request.trial_id, "hyperparameters_supplied": has_explicit}
        )
    if not has_trial:
        return
    if request.search_run_id is None:
        raise AmbiguousFitSourceError(
            details={"reason": "a trial needs the search run it belongs to"}
        )
    owning_search_run_id, _trial = search_runs.get_trial(request.trial_id or 0)
    if owning_search_run_id != request.search_run_id:
        raise TrialNotInSearchError(
            details={
                "trial_id": request.trial_id,
                "search_run_id": request.search_run_id,
                "actual_search_run_id": owning_search_run_id,
            }
        )
    search_run = search_runs.get(request.search_run_id)
    if search_run.strategy_version_id != view.strategy_version_id:
        raise SearchRunVersionMismatchError(
            details={
                "search_run_id": request.search_run_id,
                "search_run_version_id": search_run.strategy_version_id,
                "requested_version_id": view.strategy_version_id,
            }
        )


@router.get(STRATEGY_VERSION_MODEL, response_model=TrainedModelResponse)
def read_trained_model(
    strategy_id: int,
    version_id: int,
    strategy_reads: InjectedStrategyReads,
    trained_models: InjectedTrainedModels,
) -> TrainedModelResponse:
    _required_version_view(strategy_reads, strategy_id, version_id)
    record = trained_models.active_for_version(version_id)
    if record is None:
        raise TrainedModelMissingError(details={"strategy_version_id": version_id})
    return TrainedModelResponse.from_record(record)
