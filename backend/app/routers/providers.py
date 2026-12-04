"""The FastAPI providers every router resolves its collaborators through.

The container is described here as a Protocol rather than imported from
app/dependencies.py, because that module imports every builtin registration -
including the exchange adapter, whose venue constants no router may reach.
A router therefore depends on the shape of
the object graph and never on how it is built.
"""

from __future__ import annotations

from typing import Annotated, Final, Protocol, cast

from fastapi import Depends, FastAPI, Request

from app.config.settings import Settings
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.exchanges.exchange_registry import ExchangeRegistry
from app.domain.export.result_exporter_registry import ResultExporterRegistry
from app.domain.indicators.indicator_registry import IndicatorRegistry
from app.domain.labeling.label_builder_registry import LabelBuilderRegistry
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.metrics.metric_registry import MetricRegistry
from app.domain.search.hyperparameter_search_registry import HyperparameterSearchRegistry
from app.domain.simulation.benchmark_policy_registry import BenchmarkPolicyRegistry
from app.domain.simulation.cost_model_registry import CostModelRegistry
from app.domain.simulation.impact_model_registry import ImpactModelRegistry
from app.domain.simulation.position_sizer_registry import PositionSizerRegistry
from app.domain.strategies.condition_operator_registry import ConditionOperatorRegistry
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.repositories.backtest_run_repository import BacktestRunRepository
from app.repositories.bar_adjustment_span_repository import BarAdjustmentSpanRepository
from app.repositories.bar_repository import BarRepository
from app.repositories.indicator_config_repository import IndicatorConfigRepository
from app.repositories.job_repository import JobRepository
from app.repositories.platform_metrics_repository import PlatformMetricsRepository
from app.repositories.price_source_registry import PriceSourceRegistry
from app.repositories.schema_version_repository import SchemaVersionRepository
from app.repositories.search_run_repository import SearchRunRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.repositories.strategy_write_repository import StrategyWriteRepository
from app.repositories.symbol_repository import SymbolRepository
from app.repositories.trained_model_repository import TrainedModelRepository
from app.services.artifact_store_service import ArtifactStoreService
from app.services.bar_coverage import BarCoverage
from app.services.bar_fetch_planner import BarFetchPlanner
from app.services.bar_quality_service import BarQualityService
from app.services.bar_storage_service import BarStorageService
from app.services.candidate_grid_validator import CandidateGridValidator
from app.services.catalog_serializer import CatalogSerializer
from app.services.indicator_registry_service import IndicatorRegistryService
from app.services.indicator_service import IndicatorService
from app.services.job_subject_namer import JobSubjectNamer
from app.services.label_threshold_preview_service import LabelThresholdPreviewService
from app.services.parameter_resolver import ParameterResolver
from app.services.period_set_planner import PeriodSetPlanner
from app.services.registry_consistency_checker import RegistryConsistencyChecker
from app.services.run_comparison_builder import RunComparisonBuilder
from app.services.run_window_resolver import RunWindowResolver
from app.services.strategy_list_service import StrategyListService
from app.services.symbol_list_service import SymbolListService
from app.services.symbol_resolution_service import SymbolResolutionService
from app.services.symbol_usage_recorder import SymbolUsageRecorder
from app.services.trading_calendar_service import TradingCalendarService
from app.services.window_validator import WindowValidator


class RegistryContainer(Protocol):
    """Every extension-point registry, as the catalog router reads them."""

    exchanges: ExchangeRegistry
    indicators: IndicatorRegistry
    learners: LearnerRegistry
    label_builders: LabelBuilderRegistry
    operators: ConditionOperatorRegistry
    strategy_kinds: StrategyKindRegistry
    searches: HyperparameterSearchRegistry
    metrics: MetricRegistry
    cost_models: CostModelRegistry
    impact_models: ImpactModelRegistry
    position_sizers: PositionSizerRegistry
    benchmark_policies: BenchmarkPolicyRegistry
    price_sources: PriceSourceRegistry
    result_exporters: ResultExporterRegistry


class DependencyContainer(Protocol):
    settings: Settings
    registries: RegistryContainer
    exchange: ExchangeAdapter
    symbol_repository: SymbolRepository
    bar_repository: BarRepository
    job_repository: JobRepository
    strategy_repository: StrategyReadRepository
    run_repository: BacktestRunRepository
    trained_model_repository: TrainedModelRepository
    search_run_repository: SearchRunRepository
    platform_metrics_repository: PlatformMetricsRepository
    schema_version_repository: SchemaVersionRepository
    indicator_config_repository: IndicatorConfigRepository
    calendar_service: TradingCalendarService
    indicator_service: IndicatorService
    indicator_registry_service: IndicatorRegistryService
    bar_coverage: BarCoverage
    bar_quality_service: BarQualityService
    adjustment_span_repository: BarAdjustmentSpanRepository
    bar_fetch_planner: BarFetchPlanner
    label_threshold_preview_service: LabelThresholdPreviewService
    symbol_resolution_service: SymbolResolutionService
    window_validator: WindowValidator
    run_window_resolver: RunWindowResolver
    period_set_planner: PeriodSetPlanner
    symbol_list_service: SymbolListService
    symbol_usage_recorder: SymbolUsageRecorder
    strategy_list_service: StrategyListService
    run_comparison_builder: RunComparisonBuilder
    job_subject_namer: JobSubjectNamer
    artifact_store_service: ArtifactStoreService
    bar_storage_service: BarStorageService
    registry_consistency_checker: RegistryConsistencyChecker


DEPENDENCIES_STATE_ATTRIBUTE: Final = "dependencies"


def install_dependencies(app: FastAPI, dependencies: object) -> None:
    """Called once by the application factory; the container is read back
    through get_dependencies and never built per request."""
    setattr(app.state, DEPENDENCIES_STATE_ATTRIBUTE, dependencies)


def get_dependencies(request: Request) -> DependencyContainer:
    return cast(DependencyContainer, getattr(request.app.state, DEPENDENCIES_STATE_ATTRIBUTE))


InjectedContainer = Annotated[DependencyContainer, Depends(get_dependencies)]


def get_settings_dependency(container: InjectedContainer) -> Settings:
    return container.settings


def get_registries(container: InjectedContainer) -> RegistryContainer:
    return container.registries


def get_exchange(container: InjectedContainer) -> ExchangeAdapter:
    return container.exchange


def get_symbol_repository(container: InjectedContainer) -> SymbolRepository:
    return container.symbol_repository


def get_bar_repository(container: InjectedContainer) -> BarRepository:
    return container.bar_repository


def get_job_repository(container: InjectedContainer) -> JobRepository:
    return container.job_repository


def get_strategy_read_repository(container: InjectedContainer) -> StrategyReadRepository:
    return container.strategy_repository


def get_strategy_write_repository(container: InjectedContainer) -> StrategyWriteRepository:
    """One object serves both halves; a Protocol attribute can name only one
    of them, so the write half is narrowed here rather than by declaring a
    second field the container does not have."""
    return cast(StrategyWriteRepository, container.strategy_repository)


def get_run_repository(container: InjectedContainer) -> BacktestRunRepository:
    return container.run_repository


def get_trained_model_repository(container: InjectedContainer) -> TrainedModelRepository:
    return container.trained_model_repository


def get_search_run_repository(container: InjectedContainer) -> SearchRunRepository:
    return container.search_run_repository


def get_platform_metrics_repository(container: InjectedContainer) -> PlatformMetricsRepository:
    return container.platform_metrics_repository


def get_schema_version_repository(container: InjectedContainer) -> SchemaVersionRepository:
    return container.schema_version_repository


def get_calendar_service(container: InjectedContainer) -> TradingCalendarService:
    return container.calendar_service


def get_indicator_service(container: InjectedContainer) -> IndicatorService:
    return container.indicator_service


def get_indicator_config_repository(container: InjectedContainer) -> IndicatorConfigRepository:
    return container.indicator_config_repository


def get_indicator_registry_service(container: InjectedContainer) -> IndicatorRegistryService:
    return container.indicator_registry_service


def get_bar_fetch_planner(container: InjectedContainer) -> BarFetchPlanner:
    return container.bar_fetch_planner


def get_bar_coverage(container: InjectedContainer) -> BarCoverage:
    return container.bar_coverage


def get_bar_quality_service(container: InjectedContainer) -> BarQualityService:
    return container.bar_quality_service


def get_adjustment_span_repository(
    container: InjectedContainer,
) -> BarAdjustmentSpanRepository:
    return container.adjustment_span_repository


def get_label_threshold_preview_service(
    container: InjectedContainer,
) -> LabelThresholdPreviewService:
    return container.label_threshold_preview_service


def get_symbol_resolution_service(container: InjectedContainer) -> SymbolResolutionService:
    return container.symbol_resolution_service


def get_window_validator(container: InjectedContainer) -> WindowValidator:
    return container.window_validator


def get_run_window_resolver(container: InjectedContainer) -> RunWindowResolver:
    return container.run_window_resolver


def get_period_set_planner(container: InjectedContainer) -> PeriodSetPlanner:
    return container.period_set_planner


def get_symbol_list_service(container: InjectedContainer) -> SymbolListService:
    return container.symbol_list_service


def get_symbol_usage_recorder(container: InjectedContainer) -> SymbolUsageRecorder:
    return container.symbol_usage_recorder


def get_strategy_list_service(container: InjectedContainer) -> StrategyListService:
    return container.strategy_list_service


def get_run_comparison_builder(container: InjectedContainer) -> RunComparisonBuilder:
    return container.run_comparison_builder


def get_job_subject_namer(container: InjectedContainer) -> JobSubjectNamer:
    return container.job_subject_namer


def get_artifact_store_service(container: InjectedContainer) -> ArtifactStoreService:
    return container.artifact_store_service


def get_bar_storage_service(container: InjectedContainer) -> BarStorageService:
    return container.bar_storage_service


def get_registry_consistency_checker(
    container: InjectedContainer,
) -> RegistryConsistencyChecker:
    return container.registry_consistency_checker


def get_catalog_serializer() -> CatalogSerializer:
    return CatalogSerializer()


def get_candidate_grid_validator(container: InjectedContainer) -> CandidateGridValidator:
    """Built from the registries for the same reason the learner parameter
    resolver below is: it is a rule about what the registries hold, and it has
    no state of its own to keep between requests."""
    registries = container.registries
    return CandidateGridValidator(registries.searches, registries.learners)


def get_learner_parameter_resolver(container: InjectedContainer) -> ParameterResolver:
    registry = container.registries.learners
    return ParameterResolver(lambda key: registry.get(key).parameters)


def get_label_parameter_resolver(container: InjectedContainer) -> ParameterResolver:
    registry = container.registries.label_builders
    return ParameterResolver(lambda key: registry.get(key).parameters)
