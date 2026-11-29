"""The single composition root for a run (S-6.16).

It is the only place that knows the order of the pipeline and the only place
that decides which periods a request produces. It holds no branch on strategy
kind: the registry's `requires_training` flag is what distinguishes a version
that needs an artifact from one that does not (S-24.11).
"""

from __future__ import annotations

import uuid
from datetime import date

from app.config.logging_config import get_logger
from app.constants.log_events import BACKTEST_PERIOD_COMPLETED
from app.constants.market import (
    ORDERED_PERIODS,
    PERIOD_TEST,
    PERIOD_TRAINING,
    PERIOD_VALIDATION,
)
from app.constants.simulation import DEFAULT_IMPACT_MODEL_KEY
from app.domain.exchanges.exchange_registry import ExchangeRegistry
from app.domain.strategies.strategy import Strategy
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.models.api.backtest_request import BacktestRequest
from app.models.api.backtest_run_result import BacktestRunResult
from app.models.api.backtest_run_row import BacktestRunRow
from app.models.api.period_outcome import PeriodOutcome
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.models.api.strategy_version_view import StrategyVersionView
from app.repositories.backtest_run_repository import BacktestRunRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.services.indicator_spec_assembler import assemble_indicator_specs
from app.services.period_runner_factory import PeriodRunnerFactory
from app.services.progress_reporter import ProgressReporter
from app.services.strategy_factory import StrategyFactory
from app.services.trained_strategy_loader import TrainedStrategyLoader
from app.services.window_validator import WindowValidator

logger = get_logger(__name__)

VALIDATION_COMPLETE_PROGRESS = 0.1
REMAINING_PROGRESS = 1.0 - VALIDATION_COMPLETE_PROGRESS
INDICATORS_FIELD = "indicators"
IMPACT_MODEL_KEY_FIELD = "impact_model_key"


class BacktestOrchestrator:
    def __init__(
        self,
        strategy_read_repository: StrategyReadRepository,
        run_repository: BacktestRunRepository,
        strategy_kind_registry: StrategyKindRegistry,
        strategy_factory: StrategyFactory,
        trained_strategy_loader: TrainedStrategyLoader,
        period_runner_factory: PeriodRunnerFactory,
        window_validator: WindowValidator,
        exchange_registry: ExchangeRegistry,
    ) -> None:
        self._strategy_read_repository = strategy_read_repository
        self._run_repository = run_repository
        self._strategy_kind_registry = strategy_kind_registry
        self._strategy_factory = strategy_factory
        self._trained_strategy_loader = trained_strategy_loader
        self._period_runner_factory = period_runner_factory
        self._window_validator = window_validator
        self._exchange_registry = exchange_registry

    def run(self, request: BacktestRequest, progress: ProgressReporter) -> BacktestRunResult:
        view = self._strategy_read_repository.get_version_view(request.strategy_version_id)
        requires_training = self._strategy_kind_registry.get(view.kind).requires_training
        periods = self._validated_periods(view, request, requires_training)
        progress.report(VALIDATION_COMPLETE_PROGRESS)

        exchange = self._exchange_registry.get(view.exchange_key)
        runner = self._period_runner_factory.create(request, exchange, view.allow_short)
        indicator_specs = self._indicator_specs(view)
        strategy, trained_model_id = self._build_strategy(view, requires_training, indicator_specs)

        run_group_id = uuid.uuid4()
        run_ids: list[int] = []
        completed: list[str] = []
        for index, (period, bounds) in enumerate(periods):
            progress.raise_if_cancelled()
            outcome = runner.run(
                strategy=strategy,
                view=view,
                period=period,
                start_date=bounds[0],
                end_date=bounds[1],
                starting_capital=request.starting_capital,
                indicator_specs=indicator_specs,
            )
            run_ids.append(self._persist(view, request, run_group_id, trained_model_id, outcome))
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

    def _validated_periods(
        self,
        view: StrategyVersionView,
        request: BacktestRequest,
        requires_training: bool,
    ) -> tuple[tuple[str, tuple[date, date]], ...]:
        """A manual strategy has no stored periods, so only the test window is
        checked and only the test row is produced. An ML version is checked
        against both stored periods, including the purge gap."""
        if not requires_training or not view.has_stored_periods:
            self._window_validator.validate_standalone_window(
                request.test_start, request.test_end, view.exchange_key
            )
            return ((PERIOD_TEST, (request.test_start, request.test_end)),)

        period_set = view.period_set(request.test_start, request.test_end)
        self._window_validator.validate_test_window(period_set, view.exchange_key)
        wanted = {
            PERIOD_TRAINING: request.include_training_period,
            PERIOD_VALIDATION: request.include_validation_period,
            PERIOD_TEST: True,
        }
        selected: list[tuple[str, tuple[date, date]]] = []
        for period in ORDERED_PERIODS:
            bounds = period_set.bounds(period)
            if bounds is not None and wanted[period]:
                selected.append((period, bounds))
        return tuple(selected)

    def _indicator_specs(self, view: StrategyVersionView) -> tuple[ResolvedIndicatorSpec, ...]:
        """Parsed through the kind's own config model, so the indicator list is
        read the way that kind declares it and the orchestrator knows nothing
        about either shape."""
        parsed = self._strategy_kind_registry.get(view.kind).config_model.model_validate(
            view.config
        )
        indicators = getattr(parsed, INDICATORS_FIELD)
        return assemble_indicator_specs(indicators, view.resolved_parameters)

    def _build_strategy(
        self,
        view: StrategyVersionView,
        requires_training: bool,
        indicator_specs: tuple[ResolvedIndicatorSpec, ...],
    ) -> tuple[Strategy, int | None]:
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
        return strategy, loaded.record.id

    def _persist(
        self,
        view: StrategyVersionView,
        request: BacktestRequest,
        run_group_id: uuid.UUID,
        trained_model_id: int | None,
        outcome: PeriodOutcome,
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
            impact_model_key=self._impact_model_key(request),
            position_sizer_key=request.position_sizer_key,
            benchmark_policy_key=request.benchmark_policy_key,
            seed=request.seed,
            trained_model_id=trained_model_id,
            metrics=dict(outcome.metrics.values),
            benchmark_metrics=dict(outcome.benchmark_metrics.values),
            trade_count=outcome.trade_count,
            total_cost=outcome.total_cost,
        )
        return self._run_repository.save_period(header, outcome)

    @staticmethod
    def _impact_model_key(request: BacktestRequest) -> str:
        """The impact model is chosen inside the cost model's own config, so
        the run row records what that config resolved to."""
        key = request.cost_model_overrides.get(IMPACT_MODEL_KEY_FIELD)
        return str(key) if key else DEFAULT_IMPACT_MODEL_KEY
