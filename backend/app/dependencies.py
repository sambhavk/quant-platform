"""The composition root (S-6.1).

Every registry is populated here, once, and every service is constructed here.
This is the only module that knows the whole object graph: a component names
its collaborators as abstractions and never reaches for a singleton, which is
what lets a test build the same graph with one member swapped (S-22).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import Settings
from app.constants.market import MAX_LISTING_LAG_ROWS
from app.constants.simulation import (
    BENCHMARK_CAPITAL_FRACTION,
    EXECUTION_DELAY_DAYS,
    RISK_FREE_RATE,
)
from app.domain.exchanges.builtin_exchanges import register_builtin_exchanges
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.exchanges.exchange_registry import ExchangeRegistry
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.export.builtin_exporters import register_builtin_exporters
from app.domain.export.result_exporter_registry import ResultExporterRegistry
from app.domain.indicators.builtin_indicators import register_builtin_indicators
from app.domain.indicators.indicator_registry import IndicatorRegistry
from app.domain.labeling.builtin_label_builders import register_builtin_label_builders
from app.domain.labeling.label_builder import LabelBuilder
from app.domain.labeling.label_builder_registry import LabelBuilderRegistry
from app.domain.labeling.quantile_discretizer import QuantileDiscretizer
from app.domain.learners.builtin_learners import register_builtin_learners
from app.domain.learners.builtin_serializers import register_builtin_serializers
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.learners.learner_serializer_registry import LearnerSerializerRegistry
from app.domain.market.timeframe import Timeframe
from app.domain.metrics.builtin_metrics import register_builtin_metrics
from app.domain.metrics.metric_registry import MetricRegistry
from app.domain.search.builtin_searches import register_builtin_searches
from app.domain.search.hyperparameter_search_registry import HyperparameterSearchRegistry
from app.domain.simulation.benchmark_policy_registry import BenchmarkPolicyRegistry
from app.domain.simulation.builtin_benchmark_policies import (
    register_builtin_benchmark_policies,
)
from app.domain.simulation.builtin_cost_models import register_builtin_cost_models
from app.domain.simulation.builtin_impact_models import register_builtin_impact_models
from app.domain.simulation.builtin_position_sizers import register_builtin_position_sizers
from app.domain.simulation.cost_model_factory import CostModelFactory
from app.domain.simulation.cost_model_registry import CostModelRegistry
from app.domain.simulation.impact_model_registry import ImpactModelRegistry
from app.domain.simulation.position_sizer_registry import PositionSizerRegistry
from app.domain.strategies.builtin_operators import register_builtin_operators
from app.domain.strategies.builtin_strategy_kinds import register_builtin_strategy_kinds
from app.domain.strategies.condition_operator_registry import ConditionOperatorRegistry
from app.domain.strategies.rule_evaluator import RuleEvaluator
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.models.api.backtest_request import BacktestRequest
from app.repositories.backtest_run_repository import BacktestRunRepository
from app.repositories.bar_repository import BarRepository
from app.repositories.bar_repository_registry import BarRepositoryRegistry
from app.repositories.file_system_model_artifact_repository import (
    FileSystemModelArtifactRepository,
)
from app.repositories.job_repository import JobRepository
from app.repositories.model_artifact_repository import ModelArtifactRepository
from app.repositories.platform_metrics_repository import PlatformMetricsRepository
from app.repositories.postgres_backtest_run_repository import PostgresBacktestRunRepository
from app.repositories.postgres_daily_bar_repository import PostgresDailyBarRepository
from app.repositories.postgres_job_repository import PostgresJobRepository
from app.repositories.postgres_platform_metrics_repository import (
    PostgresPlatformMetricsRepository,
)
from app.repositories.postgres_schema_version_repository import (
    PostgresSchemaVersionRepository,
)
from app.repositories.postgres_search_run_repository import PostgresSearchRunRepository
from app.repositories.postgres_strategy_repository import PostgresStrategyRepository
from app.repositories.postgres_symbol_repository import PostgresSymbolRepository
from app.repositories.postgres_trained_model_repository import PostgresTrainedModelRepository
from app.repositories.price_source_registry import PriceSourceRegistry
from app.repositories.schema_version_repository import SchemaVersionRepository
from app.repositories.search_run_repository import SearchRunRepository
from app.repositories.symbol_repository import SymbolRepository
from app.repositories.trained_model_repository import TrainedModelRepository
from app.repositories.yfinance_price_source_repository import YFinancePriceSourceRepository
from app.services.backtest_orchestrator import BacktestOrchestrator
from app.services.builtin_job_handlers import register_builtin_job_handlers
from app.services.hyperparameter_search_service import HyperparameterSearchService
from app.services.indicator_service import IndicatorService
from app.services.job_handler_registry import JobHandlerRegistry
from app.services.job_handlers.hyperparameter_search_job_handler import SearchServiceFactory
from app.services.market_data_sync_service import MarketDataSyncService
from app.services.model_fit_service import ModelFitService
from app.services.period_runner import PeriodRunner
from app.services.period_runner_factory import PeriodRunnerFactory
from app.services.strategy_factory import StrategyFactory
from app.services.trading_calendar_service import TradingCalendarService
from app.services.trained_strategy_loader import TrainedStrategyLoader
from app.services.training_data_builder import TrainingDataBuilder
from app.services.validation_scorer import ValidationScorer
from app.services.window_validator import WindowValidator

EPOCH_PLACEHOLDER_START = date(2000, 1, 1)
EPOCH_PLACEHOLDER_END = date(2000, 12, 31)


@dataclass(frozen=True, slots=True)
class Registries:
    exchanges: ExchangeRegistry
    indicators: IndicatorRegistry
    learners: LearnerRegistry
    learner_serializers: LearnerSerializerRegistry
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
    bar_repositories: BarRepositoryRegistry
    result_exporters: ResultExporterRegistry
    job_handlers: JobHandlerRegistry


@dataclass(frozen=True, slots=True)
class Dependencies:
    settings: Settings
    session_factory: sessionmaker[Session]
    registries: Registries
    exchange: ExchangeAdapter
    symbol_repository: SymbolRepository
    bar_repository: BarRepository
    job_repository: JobRepository
    strategy_repository: PostgresStrategyRepository
    run_repository: BacktestRunRepository
    trained_model_repository: TrainedModelRepository
    search_run_repository: SearchRunRepository
    artifact_repository: ModelArtifactRepository
    platform_metrics_repository: PlatformMetricsRepository
    schema_version_repository: SchemaVersionRepository
    calendar_service: TradingCalendarService
    indicator_service: IndicatorService
    window_validator: WindowValidator
    strategy_factory: StrategyFactory
    training_data_builder: TrainingDataBuilder
    period_runner_factory: PeriodRunnerFactory
    market_data_sync_service: MarketDataSyncService
    orchestrator: BacktestOrchestrator
    model_fit_service: ModelFitService
    search_service_factory: SearchServiceFactory


def build_registries(settings: Settings, session_factory: sessionmaker[Session]) -> Registries:
    """Populated in one place and in one order, so the registry-consistency
    check of S-15.4 has a complete picture at startup."""
    exchanges = ExchangeRegistry()
    register_builtin_exchanges(
        exchanges,
        ExchangeSettings(
            calendar_source_symbol=settings.nse_calendar_symbol,
            benchmark_symbol=settings.nse_benchmark_symbol,
            trading_days_per_year=settings.nse_trading_days_per_year,
        ),
    )
    exchange = exchanges.get(settings.default_exchange_key)

    indicators = IndicatorRegistry()
    register_builtin_indicators(indicators)
    learners = LearnerRegistry()
    register_builtin_learners(learners)
    learner_serializers = LearnerSerializerRegistry()
    register_builtin_serializers(learner_serializers)
    label_builders = LabelBuilderRegistry()
    register_builtin_label_builders(label_builders)
    operators = ConditionOperatorRegistry()
    register_builtin_operators(operators)
    strategy_kinds = StrategyKindRegistry()
    register_builtin_strategy_kinds(strategy_kinds)
    searches = HyperparameterSearchRegistry()
    register_builtin_searches(searches)
    metrics = MetricRegistry()
    register_builtin_metrics(metrics)

    impact_models = ImpactModelRegistry()
    register_builtin_impact_models(impact_models)
    cost_models = CostModelRegistry()
    register_builtin_cost_models(cost_models, (exchange.key,), (exchange.key,))
    position_sizers = PositionSizerRegistry()
    register_builtin_position_sizers(position_sizers)
    benchmark_policies = BenchmarkPolicyRegistry()
    register_builtin_benchmark_policies(benchmark_policies)

    price_sources = PriceSourceRegistry()
    price_sources.register(
        YFinancePriceSourceRepository(
            request_timeout_seconds=settings.yfinance_request_timeout_seconds,
            max_retries=settings.yfinance_max_retries,
            retry_backoff_seconds=settings.yfinance_retry_backoff_seconds,
        )
    )
    bar_repositories = BarRepositoryRegistry()
    bar_repositories.register(PostgresDailyBarRepository(session_factory, exchange))
    result_exporters = ResultExporterRegistry()
    register_builtin_exporters(result_exporters)

    return Registries(
        exchanges=exchanges,
        indicators=indicators,
        learners=learners,
        learner_serializers=learner_serializers,
        label_builders=label_builders,
        operators=operators,
        strategy_kinds=strategy_kinds,
        searches=searches,
        metrics=metrics,
        cost_models=cost_models,
        impact_models=impact_models,
        position_sizers=position_sizers,
        benchmark_policies=benchmark_policies,
        price_sources=price_sources,
        bar_repositories=bar_repositories,
        result_exporters=result_exporters,
        job_handlers=JobHandlerRegistry(),
    )


def build_dependencies(settings: Settings, session_factory: sessionmaker[Session]) -> Dependencies:
    registries = build_registries(settings, session_factory)
    exchange = registries.exchanges.get(settings.default_exchange_key)
    bar_repository = registries.bar_repositories.get(Timeframe(settings.default_timeframe))
    price_source = registries.price_sources.get(settings.default_vendor_key)

    calendar_service = TradingCalendarService(bar_repository, price_source, exchange)
    indicator_service = IndicatorService(
        bar_repository,
        registries.indicators,
        calendar_service,
        settings.warmup_safety_multiplier,
    )
    window_validator = WindowValidator(calendar_service, settings.purge_trading_days)
    strategy_factory = StrategyFactory(
        registries.strategy_kinds, RuleEvaluator(registries.operators)
    )
    training_data_builder = TrainingDataBuilder(
        indicator_service=indicator_service,
        label_builder_factory=_label_builder_factory(registries.label_builders),
        discretizer_factory=QuantileDiscretizer,
        calendar_service=calendar_service,
        bar_repository=bar_repository,
        learner_registry=registries.learners,
    )
    period_runner_factory = PeriodRunnerFactory(
        indicator_service=indicator_service,
        bar_repository=bar_repository,
        cost_model_factory=CostModelFactory(registries.cost_models, registries.impact_models),
        position_sizer_registry=registries.position_sizers,
        benchmark_policy_registry=registries.benchmark_policies,
        metric_registry=registries.metrics,
        benchmark_capital_fraction=BENCHMARK_CAPITAL_FRACTION,
        risk_free_rate=RISK_FREE_RATE,
        execution_delay_days=EXECUTION_DELAY_DAYS,
    )
    strategy_repository = PostgresStrategyRepository(session_factory)
    run_repository = PostgresBacktestRunRepository(session_factory)
    trained_model_repository = PostgresTrainedModelRepository(session_factory)
    search_run_repository = PostgresSearchRunRepository(session_factory)
    artifact_repository = FileSystemModelArtifactRepository(settings.model_artifact_dir)
    job_repository = PostgresJobRepository(session_factory)
    symbol_repository = PostgresSymbolRepository(session_factory)
    platform_metrics_repository = PostgresPlatformMetricsRepository(session_factory)
    schema_version_repository = PostgresSchemaVersionRepository(session_factory)

    market_data_sync_service = MarketDataSyncService(
        bar_repository=bar_repository,
        price_source_registry=registries.price_sources,
        calendar_service=calendar_service,
        exchange=exchange,
        max_listing_lag_rows=MAX_LISTING_LAG_ROWS,
        symbol_repository=symbol_repository,
    )
    orchestrator = BacktestOrchestrator(
        strategy_read_repository=strategy_repository,
        run_repository=run_repository,
        strategy_kind_registry=registries.strategy_kinds,
        strategy_factory=strategy_factory,
        trained_strategy_loader=TrainedStrategyLoader(
            trained_model_repository=trained_model_repository,
            artifact_repository=artifact_repository,
            learner_registry=registries.learners,
            serializer_registry=registries.learner_serializers,
        ),
        period_runner_factory=period_runner_factory,
        window_validator=window_validator,
        exchange_registry=registries.exchanges,
    )
    model_fit_service = ModelFitService(
        strategy_read_repository=strategy_repository,
        strategy_kind_registry=registries.strategy_kinds,
        learner_registry=registries.learners,
        serializer_registry=registries.learner_serializers,
        training_data_builder=training_data_builder,
        artifact_repository=artifact_repository,
        trained_model_repository=trained_model_repository,
        search_run_repository=search_run_repository,
    )
    search_service_factory = _search_service_factory(
        settings=settings,
        registries=registries,
        strategy_repository=strategy_repository,
        training_data_builder=training_data_builder,
        search_run_repository=search_run_repository,
        period_runner_factory=period_runner_factory,
        strategy_factory=strategy_factory,
        exchange=exchange,
    )

    register_builtin_job_handlers(
        registries.job_handlers,
        calendar_service=calendar_service,
        market_data_sync_service=market_data_sync_service,
        search_service_factory=search_service_factory,
        model_fit_service=model_fit_service,
        orchestrator=orchestrator,
        strategy_read_repository=strategy_repository,
    )

    return Dependencies(
        settings=settings,
        session_factory=session_factory,
        registries=registries,
        exchange=exchange,
        symbol_repository=symbol_repository,
        bar_repository=bar_repository,
        job_repository=job_repository,
        strategy_repository=strategy_repository,
        run_repository=run_repository,
        trained_model_repository=trained_model_repository,
        search_run_repository=search_run_repository,
        artifact_repository=artifact_repository,
        platform_metrics_repository=platform_metrics_repository,
        schema_version_repository=schema_version_repository,
        calendar_service=calendar_service,
        indicator_service=indicator_service,
        window_validator=window_validator,
        strategy_factory=strategy_factory,
        training_data_builder=training_data_builder,
        period_runner_factory=period_runner_factory,
        market_data_sync_service=market_data_sync_service,
        orchestrator=orchestrator,
        model_fit_service=model_fit_service,
        search_service_factory=search_service_factory,
    )


def _search_service_factory(
    settings: Settings,
    registries: Registries,
    strategy_repository: PostgresStrategyRepository,
    training_data_builder: TrainingDataBuilder,
    search_run_repository: SearchRunRepository,
    period_runner_factory: PeriodRunnerFactory,
    strategy_factory: StrategyFactory,
    exchange: ExchangeAdapter,
) -> SearchServiceFactory:
    """The objective is chosen per search run, and the scorer is built around
    it, so the objective is one argument rather than a branch anywhere (D-17).

    The scoring runner is built with the platform defaults rather than a
    request's cost model: a trial is compared with other trials of the same
    search, and the comparison only has to be consistent, not identical to the
    eventual backtest's cost configuration.
    """

    def build(objective_key: str) -> HyperparameterSearchService:
        scoring_request = BacktestRequest(
            strategy_version_id=0,
            test_start=EPOCH_PLACEHOLDER_START,
            test_end=EPOCH_PLACEHOLDER_END,
            starting_capital=settings.default_starting_capital,
            cost_model_key=settings.default_cost_model_key,
            seed=0,
        )
        runner: PeriodRunner = period_runner_factory.create(
            scoring_request, exchange, allow_short=False
        )
        return HyperparameterSearchService(
            strategy_read_repository=strategy_repository,
            strategy_kind_registry=registries.strategy_kinds,
            search_registry=registries.searches,
            learner_registry=registries.learners,
            training_data_builder=training_data_builder,
            validation_scorer=ValidationScorer(runner, strategy_factory, objective_key),
            search_run_repository=search_run_repository,
            starting_capital=settings.default_starting_capital,
        )

    return build


def _label_builder_factory(
    registry: LabelBuilderRegistry,
) -> Callable[[str, Any], LabelBuilder]:
    def build(key: str, parameters: Any) -> LabelBuilder:
        return registry.build(key, dict(parameters))

    return build
