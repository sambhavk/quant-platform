"""The single composition root for a run (S-6.16).

It is the only place that knows the order of the pipeline. Which periods a
request produces is `RunWindowResolver`'s answer, because the router has to
give the same answer before the job is queued (S-25.2 G-4). It holds no branch
on strategy kind: the registry's `requires_training` flag is what distinguishes
a version that needs an artifact from one that does not (S-24.11).
"""

from __future__ import annotations

import uuid
from typing import Any

from app.config.logging_config import get_logger
from app.constants.jobs import PAYLOAD_DUMP_MODE
from app.constants.log_events import BACKTEST_PERIOD_COMPLETED
from app.domain.exchanges.exchange_registry import ExchangeRegistry
from app.domain.strategies.strategy import Strategy
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.models.api.backtest_request import BacktestRequest
from app.models.api.backtest_run_result import BacktestRunResult
from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.frozen_simulation_config import FrozenSimulationConfig
from app.models.api.period_outcome import PeriodOutcome
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.models.api.strategy_version_view import StrategyVersionView
from app.models.api.trained_model_record import TrainedModelRecord
from app.repositories.backtest_run_repository import BacktestRunRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.services.indicator_spec_assembler import assemble_indicator_specs
from app.services.period_runner_factory import PeriodRunnerFactory
from app.services.progress_reporter import ProgressReporter
from app.services.run_window_resolver import RunWindowResolver
from app.services.simulation_config_freezer import SimulationConfigFreezer
from app.services.strategy_factory import StrategyFactory
from app.services.trained_strategy_loader import TrainedStrategyLoader

logger = get_logger(__name__)

VALIDATION_COMPLETE_PROGRESS = 0.1
REMAINING_PROGRESS = 1.0 - VALIDATION_COMPLETE_PROGRESS
INDICATORS_FIELD = "indicators"


class BacktestOrchestrator:
    def __init__(
        self,
        strategy_read_repository: StrategyReadRepository,
        run_repository: BacktestRunRepository,
        strategy_kind_registry: StrategyKindRegistry,
        strategy_factory: StrategyFactory,
        trained_strategy_loader: TrainedStrategyLoader,
        period_runner_factory: PeriodRunnerFactory,
        run_window_resolver: RunWindowResolver,
        simulation_config_freezer: SimulationConfigFreezer,
        exchange_registry: ExchangeRegistry,
    ) -> None:
        self._strategy_read_repository = strategy_read_repository
        self._run_repository = run_repository
        self._strategy_kind_registry = strategy_kind_registry
        self._strategy_factory = strategy_factory
        self._trained_strategy_loader = trained_strategy_loader
        self._period_runner_factory = period_runner_factory
        self._run_window_resolver = run_window_resolver
        self._simulation_config_freezer = simulation_config_freezer
        self._exchange_registry = exchange_registry

    def run(self, request: BacktestRequest, progress: ProgressReporter) -> BacktestRunResult:
        view = self._strategy_read_repository.get_version_view(request.strategy_version_id)
        requires_training = self._strategy_kind_registry.get(view.kind).requires_training
        periods = self._run_window_resolver.resolve(view, request)
        progress.report(VALIDATION_COMPLETE_PROGRESS)

        exchange = self._exchange_registry.get(view.exchange_key)
        runner = self._period_runner_factory.create(request, exchange, view.allow_short)
        indicators = self._pinned_indicators(view)
        indicator_specs = assemble_indicator_specs(indicators, view.resolved_parameters)
        strategy, trained_model = self._build_strategy(view, requires_training, indicator_specs)
        simulation_config = self._simulation_config_freezer.freeze(
            request,
            exchange,
            tuple(entry.indicator_config_id for entry in indicators),
            None if trained_model is None else trained_model.artifact_sha256,
        )

        run_group_id = uuid.uuid4()
        run_ids: list[int] = []
        completed: list[str] = []
        for index, (period, bounds) in enumerate(periods):
            progress.raise_if_cancelled()
            inputs = runner.prepare(view, bounds[0], bounds[1], indicator_specs)
            outcome = runner.run(
                strategy=strategy,
                view=view,
                period=period,
                inputs=inputs,
                starting_capital=request.starting_capital,
            )
            run_ids.append(
                self._persist(
                    view=view,
                    request=request,
                    run_group_id=run_group_id,
                    trained_model_id=None if trained_model is None else trained_model.id,
                    outcome=outcome,
                    simulation_config=simulation_config,
                )
            )
            completed.append(period)
            logger.bind(
                strategy_version_id=view.strategy_version_id,
                period=period,
                backtest_run_id=run_ids[-1],
            ).info(BACKTEST_PERIOD_COMPLETED)
            progress.report(
                VALIDATION_COMPLETE_PROGRESS + REMAINING_PROGRESS * (index + 1) / len(periods)
            )
        return BacktestRunResult(
            run_group_id=run_group_id, run_ids=tuple(run_ids), periods=tuple(completed)
        )

    def _pinned_indicators(self, view: StrategyVersionView) -> tuple[Any, ...]:
        """The version's indicator entries, parsed through the kind's own
        config model so the list is read the way that kind declares it and the
        orchestrator knows nothing about either shape. Returned rather than
        turned straight into specs, because the run also has to record which
        configurations those entries pinned (S-25.2 G-7)."""
        parsed = self._strategy_kind_registry.get(view.kind).config_model.model_validate(
            view.config
        )
        return tuple(getattr(parsed, INDICATORS_FIELD))

    def _build_strategy(
        self,
        view: StrategyVersionView,
        requires_training: bool,
        indicator_specs: tuple[ResolvedIndicatorSpec, ...],
    ) -> tuple[Strategy, TrainedModelRecord | None]:
        if not requires_training:
            return self._strategy_factory.create(view.kind, view.config), None
        loaded = self._trained_strategy_loader.load_active(
            view, tuple(spec.column_name for spec in indicator_specs)
        )
        strategy = self._strategy_factory.create(
            view.kind,
            view.config,
            learner=loaded.learner,
            learner_definition=loaded.definition,
            discretizer=loaded.discretizer,
            label_thresholds=loaded.label_thresholds,
        )
        return strategy, loaded.record

    def _persist(
        self,
        view: StrategyVersionView,
        request: BacktestRequest,
        run_group_id: uuid.UUID,
        trained_model_id: int | None,
        outcome: PeriodOutcome,
        simulation_config: FrozenSimulationConfig,
    ) -> int:
        header = BacktestRunRow(
            run_group_id=run_group_id,
            strategy_version_id=view.strategy_version_id,
            period=outcome.period,
            start_date=outcome.start_date,
            end_date=outcome.end_date,
            starting_capital=request.starting_capital,
            exchange_id=view.exchange_id,
            timeframe=request.timeframe,
            cost_model_key=request.cost_model_key,
            cost_model_config=request.cost_model_overrides,
            impact_model_key=simulation_config.impact_model_key,
            position_sizer_key=request.position_sizer_key,
            benchmark_policy_key=request.benchmark_policy_key,
            seed=request.seed,
            trained_model_id=trained_model_id,
            metrics=dict(outcome.metrics.values),
            benchmark_metrics=dict(outcome.benchmark_metrics.values),
            trade_count=outcome.trade_count,
            total_cost=outcome.total_cost,
            simulation_config=simulation_config.model_dump(mode=PAYLOAD_DUMP_MODE),
        )
        return self._run_repository.save_period(header, outcome)
