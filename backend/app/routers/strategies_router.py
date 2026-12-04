"""The strategy and version endpoints.

Creating a version is synchronous because resolution is pure and in memory
; training is two jobs with a human decision between them, so
the search and the fit endpoints enqueue and answer 202.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.constants.endpoints import (
    HTTP_STATUS_ACCEPTED,
    HTTP_STATUS_CREATED,
    STRATEGIES,
    STRATEGY_ARCHIVE,
    STRATEGY_BY_ID,
    STRATEGY_VERSION_FIT,
    STRATEGY_VERSION_LABEL_PREVIEW,
    STRATEGY_VERSION_MODEL,
    STRATEGY_VERSION_SEARCH,
    STRATEGY_VERSIONS,
)
from app.constants.jobs import JOB_TYPE_HYPERPARAMETER_SEARCH, JOB_TYPE_MODEL_FIT
from app.constants.labeling import (
    MAXIMUM_FORWARD_DAYS,
    MINIMUM_FORWARD_DAYS,
    QUANTILE_MAXIMUM,
    QUANTILE_MINIMUM,
)
from app.constants.strategies import CONFIG_FIELD_LEARNER_KEY
from app.domain.labeling.label_horizon import LabelHorizon
from app.exceptions.ambiguous_fit_source_error import AmbiguousFitSourceError
from app.exceptions.search_run_version_mismatch_error import SearchRunVersionMismatchError
from app.exceptions.strategy_version_not_found_error import StrategyVersionNotFoundError
from app.exceptions.trained_model_missing_error import TrainedModelMissingError
from app.exceptions.training_not_applicable_error import TrainingNotApplicableError
from app.exceptions.trial_not_in_search_error import TrialNotInSearchError
from app.exceptions.validation_period_required_error import ValidationPeriodRequiredError
from app.models.api.hyperparameter_search_payload import HyperparameterSearchPayload
from app.models.api.job_accepted_response import JobAcceptedResponse
from app.models.api.label_threshold_preview_response import LabelThresholdPreviewResponse
from app.models.api.model_fit_payload import ModelFitPayload
from app.models.api.page import Page
from app.models.api.search_request import SearchRequest
from app.models.api.strategy_create_request import StrategyCreateRequest
from app.models.api.strategy_detail_response import StrategyDetailResponse
from app.models.api.strategy_list_response import StrategyListResponse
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
    get_candidate_grid_validator,
    get_indicator_registry_service,
    get_job_repository,
    get_label_parameter_resolver,
    get_label_threshold_preview_service,
    get_learner_parameter_resolver,
    get_registries,
    get_search_run_repository,
    get_strategy_list_service,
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
from app.services.candidate_grid_validator import CandidateGridValidator
from app.services.indicator_registry_service import IndicatorRegistryService
from app.services.label_threshold_preview_service import LabelThresholdPreviewService
from app.services.parameter_resolver import ParameterResolver
from app.services.strategy_list_service import StrategyListService
from app.services.window_validator import WindowValidator

router = APIRouter(tags=["strategies"])

InjectedStrategyReads = Annotated[StrategyReadRepository, Depends(get_strategy_read_repository)]
InjectedStrategies = Annotated[StrategyWriteRepository, Depends(get_strategy_write_repository)]
InjectedSymbols = Annotated[SymbolRepository, Depends(get_symbol_repository)]
InjectedRegistries = Annotated[RegistryContainer, Depends(get_registries)]
InjectedJobs = Annotated[JobRepository, Depends(get_job_repository)]
InjectedTrainedModels = Annotated[TrainedModelRepository, Depends(get_trained_model_repository)]
InjectedSearchRuns = Annotated[SearchRunRepository, Depends(get_search_run_repository)]
InjectedCandidateGrids = Annotated[CandidateGridValidator, Depends(get_candidate_grid_validator)]
InjectedWindows = Annotated[WindowValidator, Depends(get_window_validator)]
InjectedListing = Annotated[StrategyListService, Depends(get_strategy_list_service)]
InjectedIndicatorRegistry = Annotated[
    IndicatorRegistryService, Depends(get_indicator_registry_service)
]
InjectedLearnerResolver = Annotated[ParameterResolver, Depends(get_learner_parameter_resolver)]
InjectedLabelResolver = Annotated[ParameterResolver, Depends(get_label_parameter_resolver)]
InjectedLabelPreviews = Annotated[
    LabelThresholdPreviewService, Depends(get_label_threshold_preview_service)
]
KindQuery = Annotated[str | None, Query(min_length=1)]
ForwardDaysQuery = Annotated[int | None, Query(ge=MINIMUM_FORWARD_DAYS, le=MAXIMUM_FORWARD_DAYS)]
# Strictly inside the declared bounds: 0 and 1 name the extreme of the
# distribution, which is not a threshold any bar can be compared against.
QuantileQuery = Annotated[float | None, Query(gt=QUANTILE_MINIMUM, lt=QUANTILE_MAXIMUM)]


def _assembler(
    kind: str,
    registries: RegistryContainer,
    indicator_registry: IndicatorRegistryService,
    learner_resolver: ParameterResolver,
    label_resolver: ParameterResolver,
    windows: WindowValidator,
) -> StrategyVersionAssembler:
    """The kind's registered definition owns its config model and whether it
    is trained, so neither is written here."""
    definition = registries.strategy_kinds.get(kind)
    return StrategyVersionAssembler(
        config_model=definition.config_model,
        requires_training=definition.requires_training,
        indicator_registry=indicator_registry,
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


@router.get(STRATEGIES, response_model=Page[StrategyListResponse])
def list_strategies(
    listing: InjectedListing,
    limit: LimitQuery = DEFAULT_LIMIT,
    offset: OffsetQuery = DEFAULT_OFFSET,
    kind: KindQuery = None,
    include_archived: bool = False,
) -> Page[StrategyListResponse]:
    """Every column the Strategies table prints, including the two it has to
    derive - "Can it run?" and whether the pinned indicator configurations are
    still the active ones."""
    return paginate(
        list(listing.list_rows(limit, offset, kind, include_archived)),
        listing.count_rows(kind, include_archived),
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
    indicator_registry: InjectedIndicatorRegistry,
    learner_resolver: InjectedLearnerResolver,
    label_resolver: InjectedLabelResolver,
) -> StrategyResponse:
    """A body with no `config` saves the strategy alone: a draft with no
    version, which the Strategies table shows as `draft_only` until the first
    version is saved (decision D-A)."""
    # Asked before the branch, because a draft body has no config for the
    # assembler to validate the kind through and the strategies CHECK would
    # otherwise answer an unknown kind with a 500.
    registries.strategy_kinds.get(request.kind)
    symbol = symbols.get(request.symbol_id)
    periods = VersionPeriods(
        training_start=request.training_start,
        training_end=request.training_end,
        validation_start=request.validation_start,
        validation_end=request.validation_end,
    )
    version = None
    if request.config is not None:
        draft = _assembler(
            request.kind, registries, indicator_registry, learner_resolver, label_resolver, windows
        ).assemble(
            request.config,
            request.parameter_choices,
            request.allow_short,
            periods,
            symbol.exchange_key,
        )
        version = _version_summary(draft, request.version_seed, periods)
    saved = strategies.create(
        StrategySummary(
            name=request.name,
            kind=request.kind,
            symbol_id=request.symbol_id,
            description=request.description,
        ),
        version,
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
    indicator_registry: InjectedIndicatorRegistry,
    learner_resolver: InjectedLearnerResolver,
    label_resolver: InjectedLabelResolver,
) -> StrategyVersionResponse:
    """The kind and the symbol belong to the strategy, so a version body
    carries neither: a version that could change either would not be a
    version of the same strategy."""
    strategy = strategies.get_with_versions(strategy_id)
    symbol = symbols.get(strategy.symbol_id)
    periods = VersionPeriods(
        training_start=request.training_start,
        training_end=request.training_end,
        validation_start=request.validation_start,
        validation_end=request.validation_end,
    )
    draft = _assembler(
        strategy.kind, registries, indicator_registry, learner_resolver, label_resolver, windows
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
    candidate_grids: InjectedCandidateGrids,
    jobs: InjectedJobs,
) -> JobAcceptedResponse:
    """One Train action; the family's registered method decides whether there
    is anything to search, so no branch here distinguishes a family with no
    hyperparameters.

    The grid is validated and resolved here rather than in the worker: a
    search is queued, so a refusal the worker makes is a failed job the user
    has to go and read instead of a 422 on the request that caused it."""
    view = _required_version_view(strategy_reads, strategy_id, version_id)
    _assert_trainable(view, registries)
    if view.validation_start is None or view.validation_end is None:
        raise ValidationPeriodRequiredError(details={"strategy_version_id": version_id})
    _assert_method_exists(view, registries, request.search_key)
    payload = HyperparameterSearchPayload(
        strategy_version_id=version_id,
        objective_key=request.objective_key,
        search_key=request.search_key,
        candidate_grid=candidate_grids.validate(
            str(view.config[CONFIG_FIELD_LEARNER_KEY]),
            request.search_key,
            request.candidate_grid or {},
        ),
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
    windows: InjectedWindows,
    jobs: InjectedJobs,
) -> JobAcceptedResponse:
    """One call does the gate's one button: confirm, refit, and run the test
    period on success."""
    view = _required_version_view(strategy_reads, strategy_id, version_id)
    _assert_trainable(view, registries)
    _assert_one_fit_source(request, view, search_runs)
    if request.run_test_period_after:
        # Refused before the fit is queued, because the run that follows it
        # has to be legal too: a confirmation whose test window overlaps the
        # training period would otherwise fit a model and then fail.
        windows.validate_test_window(
            view.period_set(request.test_start, request.test_end),
            view.exchange_key,
            LabelHorizon.for_version(view.config, view.resolved_parameters),
        )
    payload = ModelFitPayload(
        strategy_version_id=version_id,
        search_run_id=request.search_run_id,
        trial_id=request.trial_id,
        hyperparameters=(
            {name: choice.value for name, choice in request.hyperparameters.items()}
            if request.hyperparameters is not None
            else None
        ),
        fitted_on=request.fitted_on,
        run_test_period_after=request.run_test_period_after,
        test_start=request.test_start,
        test_end=request.test_end,
    )
    return accepted(jobs, JOB_TYPE_MODEL_FIT, payload, request.idempotency_key)


def _assert_method_exists(
    view: StrategyVersionView,
    registries: RegistryContainer,
    search_key: str | None,
) -> None:
    """A named method the family does not offer is refused here, so the caller
    hears about it instead of watching a job fail. The learner key
    comes from the version's own config, which is what the registry is keyed
    by."""
    if search_key is None:
        return
    registries.searches.get_by_search_key(str(view.config[CONFIG_FIELD_LEARNER_KEY]), search_key)


def _assert_one_fit_source(
    request: VersionFitRequest,
    view: StrategyVersionView,
    search_runs: SearchRunRepository,
) -> None:
    """The same rule the fit service applies, applied before the job is
    enqueued: a request that cannot be fitted must be refused at the API
    rather than as a failed job."""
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


@router.get(STRATEGY_VERSION_LABEL_PREVIEW, response_model=LabelThresholdPreviewResponse)
def read_label_threshold_preview(
    strategy_id: int,
    version_id: int,
    strategy_reads: InjectedStrategyReads,
    label_previews: InjectedLabelPreviews,
    forward_days: ForwardDaysQuery = None,
    buy_quantile: QuantileQuery = None,
    sell_quantile: QuantileQuery = None,
    training_start: date | None = None,
    training_end: date | None = None,
) -> LabelThresholdPreviewResponse:
    """What the Labels tab's quantiles resolve to in return terms. A read:
    nothing is fitted, nothing is stored, no bars are fetched, and a window
    that is not stored yet answers is_available: false rather than erroring."""
    view = _required_version_view(strategy_reads, strategy_id, version_id)
    return label_previews.preview(
        view,
        forward_days=forward_days,
        buy_quantile=buy_quantile,
        sell_quantile=sell_quantile,
        training_start=training_start,
        training_end=training_end,
    )
