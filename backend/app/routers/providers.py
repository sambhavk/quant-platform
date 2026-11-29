"""The FastAPI providers every router resolves its collaborators through
(S-6.19).

The container is described here as a Protocol rather than imported from
app/dependencies.py, because that module imports every builtin registration -
including the exchange adapter, whose venue constants no router may reach
(the import contract of S-15.4). A router therefore depends on the shape of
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
from app.repositories.bar_repository import BarRepository
from app.repositories.job_repository import JobRepository
from app.repositories.platform_metrics_repository import PlatformMetricsRepository
from app.repositories.price_source_registry import PriceSourceRegistry
from app.repositories.schema_version_repository import SchemaVersionRepository
from app.repositories.search_run_repository import SearchRunRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.repositories.strategy_write_repository import StrategyWriteRepository
from app.repositories.symbol_repository import SymbolRepository
from app.repositories.trained_model_repository import TrainedModelRepository
from app.services.catalog_serializer import CatalogSerializer
from app.services.indicator_service import IndicatorService
from app.services.parameter_resolver import ParameterResolver
from app.services.trading_calendar_service import TradingCalendarService
from app.services.window_validator import WindowValidator


class RegistryContainer(Protocol):
    """Every registry of S-24, as the catalog router reads them."""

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
    calendar_service: TradingCalendarService
    indicator_service: IndicatorService
    window_validator: WindowValidator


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


def get_window_validator(container: InjectedContainer) -> WindowValidator:
    return container.window_validator


def get_catalog_serializer() -> CatalogSerializer:
    return CatalogSerializer()


def get_indicator_parameter_resolver(container: InjectedContainer) -> ParameterResolver:
    registry = container.registries.indicators
    return ParameterResolver(lambda key: registry.get(key).parameters)


def get_learner_parameter_resolver(container: InjectedContainer) -> ParameterResolver:
    registry = container.registries.learners
    return ParameterResolver(lambda key: registry.get(key).parameters)


def get_label_parameter_resolver(container: InjectedContainer) -> ParameterResolver:
    registry = container.registries.label_builders
    return ParameterResolver(lambda key: registry.get(key).parameters)
