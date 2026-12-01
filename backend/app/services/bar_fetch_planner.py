"""The bar-fetch preflight (S-25.2 G-2).

"Bars arrive when you ask for them" only works if something can say, before
any job is enqueued, how far back the indicators reach and how much of that
span is already stored. That is this service. It exists so the answer is
computed once, from the same warmup rule the indicator frame itself uses: a
plan that under-counted the warmup would enqueue a fetch that still leaves the
plot short, and the user would press the button twice.

The warmup is taken from IndicatorService, not recomputed here, and the
indicator parameters come from the stored configurations or from the version's
own resolved_parameters - never from a catalog default read now - so a plan
for a saved version reaches back exactly as far as that version will when it
runs (R-9).
"""

from __future__ import annotations

from app.constants.strategies import CONFIG_FIELD_INDICATORS
from app.domain.strategies.strategy_kind_registry import StrategyKindRegistry
from app.models.api.bar_fetch_plan_request import BarFetchPlanRequest
from app.models.api.bar_fetch_plan_response import BarFetchPlanResponse
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec
from app.repositories.bar_repository_registry import BarRepositoryRegistry
from app.repositories.indicator_config_repository import IndicatorConfigRepository
from app.repositories.strategy_read_repository import StrategyReadRepository
from app.services.indicator_service import IndicatorService
from app.services.indicator_spec_assembler import assemble_indicator_specs
from app.services.symbol_usage_recorder import SymbolUsageRecorder
from app.services.trading_calendar_service import TradingCalendarService

NO_BARS_HELD = 0
FIRST_SESSION = 0


class BarFetchPlanner:
    def __init__(
        self,
        bar_repositories: BarRepositoryRegistry,
        calendar_service: TradingCalendarService,
        indicator_service: IndicatorService,
        indicator_configs: IndicatorConfigRepository,
        strategy_read_repository: StrategyReadRepository,
        strategy_kind_registry: StrategyKindRegistry,
        symbol_usage_recorder: SymbolUsageRecorder,
    ) -> None:
        self._bar_repositories = bar_repositories
        self._calendar_service = calendar_service
        self._indicator_service = indicator_service
        self._indicator_configs = indicator_configs
        self._strategy_read_repository = strategy_read_repository
        self._strategy_kind_registry = strategy_kind_registry
        self._symbol_usage_recorder = symbol_usage_recorder

    def plan(self, request: BarFetchPlanRequest) -> BarFetchPlanResponse:
        """The calendar is asserted first: without it the session counts would
        be silently low and `is_fetch_required: false` would tell the plot
        nothing needs fetching when in truth nothing is known."""
        self._calendar_service.assert_covers(request.start_date, request.end_date)
        bars = self._bar_repositories.get(request.timeframe)
        # Every plot and both run forms call this before they draw anything, so
        # it is the one read that reliably means somebody worked with the
        # ticker. Recorded after the calendar check, so a request that is
        # refused does not count as use (S-25.2 G-3).
        self._symbol_usage_recorder.record(request.symbol)
        sessions = self._calendar_service.get_trading_days(request.start_date, request.end_date)
        warmup_bars = self._indicator_service.warmup_bars(self._specs(request))
        fetch_start = self._indicator_service.warmup_start(sessions[FIRST_SESSION], warmup_bars)
        fetch_sessions = self._calendar_service.get_trading_days(fetch_start, request.end_date)
        held_count = bars.count_bars(request.symbol, fetch_start, request.end_date)
        missing_count = max(len(fetch_sessions) - held_count, NO_BARS_HELD)
        return BarFetchPlanResponse(
            symbol=request.symbol,
            timeframe=request.timeframe,
            requested_start=request.start_date,
            requested_end=request.end_date,
            warmup_bars=warmup_bars,
            fetch_start=fetch_start,
            session_count=len(sessions),
            held_count=held_count,
            missing_count=missing_count,
            is_fetch_required=missing_count > NO_BARS_HELD,
        )

    def _specs(self, request: BarFetchPlanRequest) -> tuple[ResolvedIndicatorSpec, ...]:
        """What the warmup is computed from. A plot names configurations
        directly; a run names a version, whose stored resolved_parameters are
        the only reproducible source for what it will compute."""
        if request.strategy_version_id is not None:
            return self._version_specs(request.strategy_version_id)
        if request.indicator_config_ids:
            return self._configuration_specs(tuple(request.indicator_config_ids))
        return ()

    def _version_specs(self, strategy_version_id: int) -> tuple[ResolvedIndicatorSpec, ...]:
        """Parsed through the kind's own config model, as the orchestrator does,
        so the planner knows nothing about either kind's config shape."""
        view = self._strategy_read_repository.get_version_view(strategy_version_id)
        parsed = self._strategy_kind_registry.get(view.kind).config_model.model_validate(
            view.config
        )
        return assemble_indicator_specs(
            getattr(parsed, CONFIG_FIELD_INDICATORS), view.resolved_parameters
        )

    def _configuration_specs(
        self, indicator_config_ids: tuple[int, ...]
    ) -> tuple[ResolvedIndicatorSpec, ...]:
        return tuple(
            ResolvedIndicatorSpec(
                indicator_key=record.indicator_key,
                column_name=record.indicator_key,
                resolved=dict(record.parameters),
            )
            for record in self._indicator_configs.get_many(indicator_config_ids)
        )
