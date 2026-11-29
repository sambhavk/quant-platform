"""The single call site that populates JobHandlerRegistry (S-24.17).

A new job type is one handler file and one register call here. The worker
resolves the handler by key and holds no branch, and jobs.job_type carries no
database CHECK, so no migration is involved either.
"""

from __future__ import annotations

from app.repositories.strategy_read_repository import StrategyReadRepository
from app.services.backtest_orchestrator import BacktestOrchestrator
from app.services.job_handler_registry import JobHandlerRegistry
from app.services.job_handlers.backtest_job_handler import BacktestJobHandler
from app.services.job_handlers.hyperparameter_search_job_handler import (
    HyperparameterSearchJobHandler,
    SearchServiceFactory,
)
from app.services.job_handlers.market_data_sync_job_handler import MarketDataSyncJobHandler
from app.services.job_handlers.model_fit_job_handler import ModelFitJobHandler
from app.services.market_data_sync_service import MarketDataSyncService
from app.services.model_fit_service import ModelFitService
from app.services.trading_calendar_service import TradingCalendarService


def register_builtin_job_handlers(
    registry: JobHandlerRegistry,
    calendar_service: TradingCalendarService,
    market_data_sync_service: MarketDataSyncService,
    search_service_factory: SearchServiceFactory,
    model_fit_service: ModelFitService,
    orchestrator: BacktestOrchestrator,
    strategy_read_repository: StrategyReadRepository,
) -> None:
    registry.register(MarketDataSyncJobHandler(calendar_service, market_data_sync_service))
    registry.register(
        HyperparameterSearchJobHandler(search_service_factory, strategy_read_repository)
    )
    registry.register(ModelFitJobHandler(model_fit_service, strategy_read_repository))
    registry.register(BacktestJobHandler(orchestrator))
