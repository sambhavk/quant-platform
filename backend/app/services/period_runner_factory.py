"""Build the PeriodRunner one backtest needs.

The orchestrator asks for a runner and gets one with every registry key in the
request already resolved. Collecting that wiring here is what keeps the
orchestrator free of entity-kind knowledge: it never names a cost model, a
sizer or a benchmark policy.
"""

from __future__ import annotations

from decimal import Decimal

from app.constants.simulation import ALLOW_NEGATIVE_CASH_DEFAULT
from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.metrics.metric_registry import MetricRegistry
from app.domain.metrics.metrics_service import MetricsService
from app.domain.simulation.benchmark_policy_registry import BenchmarkPolicyRegistry
from app.domain.simulation.cost_model_factory import CostModelFactory
from app.domain.simulation.portfolio_simulator import PortfolioSimulator
from app.domain.simulation.position_sizer import PositionSizer
from app.domain.simulation.position_sizer_registry import PositionSizerRegistry
from app.domain.simulation.sized_order_source_builder import SizedOrderSourceBuilder
from app.models.api.backtest_request import BacktestRequest
from app.repositories.bar_repository import BarRepository
from app.services.bar_coverage import BarCoverage
from app.services.benchmark_service import BenchmarkService
from app.services.indicator_service import IndicatorService
from app.services.period_runner import PeriodRunner
from app.services.sizer_parameter_resolution import resolve_sizer_parameters


class PeriodRunnerFactory:
    def __init__(
        self,
        indicator_service: IndicatorService,
        bar_repository: BarRepository,
        cost_model_factory: CostModelFactory,
        position_sizer_registry: PositionSizerRegistry,
        benchmark_policy_registry: BenchmarkPolicyRegistry,
        metric_registry: MetricRegistry,
        benchmark_capital_fraction: Decimal,
        risk_free_rate: float,
        execution_delay_days: int,
        bar_coverage: BarCoverage,
    ) -> None:
        self._indicator_service = indicator_service
        self._bar_repository = bar_repository
        self._cost_model_factory = cost_model_factory
        self._position_sizer_registry = position_sizer_registry
        self._benchmark_policy_registry = benchmark_policy_registry
        self._metric_registry = metric_registry
        self._benchmark_capital_fraction = benchmark_capital_fraction
        self._risk_free_rate = risk_free_rate
        self._execution_delay_days = execution_delay_days
        self._bar_coverage = bar_coverage

    def create(
        self, request: BacktestRequest, exchange: ExchangeAdapter, allow_short: bool
    ) -> PeriodRunner:
        cost_model = self._cost_model_factory.create(
            request.cost_model_key, request.cost_model_overrides, exchange
        )
        sizer = self._build_sizer(request)
        benchmark_sizer = self._build_benchmark_sizer()
        benchmark_policy = self._benchmark_policy_registry.get(
            request.benchmark_policy_key
        ).factory(sizer=benchmark_sizer)
        return PeriodRunner(
            indicator_service=self._indicator_service,
            bar_repository=self._bar_repository,
            order_source_builder=SizedOrderSourceBuilder(
                sizer,
                cost_model,
                allow_negative_cash=ALLOW_NEGATIVE_CASH_DEFAULT,
                execution_delay_days=self._execution_delay_days,
            ),
            simulator=PortfolioSimulator(
                cost_model,
                allow_short=allow_short,
                allow_negative_cash=ALLOW_NEGATIVE_CASH_DEFAULT,
            ),
            metrics_service=MetricsService(self._metric_registry, exchange, self._risk_free_rate),
            benchmark_service=BenchmarkService(
                self._bar_repository,
                benchmark_policy,
                self._bar_coverage,
            ),
        )

    def _build_sizer(self, request: BacktestRequest) -> PositionSizer:
        """A sizer's own parameters go through the same resolver, and the same
        declared bounds, as every other parameter in the platform.
        Resolved by the shared function, because the run row records the same
        values and the two may not drift."""
        definition = self._position_sizer_registry.get(request.position_sizer_key)
        return definition.factory(
            **resolve_sizer_parameters(definition, request.position_sizer_parameters)
        )

    def _build_benchmark_sizer(self) -> PositionSizer:
        """The benchmark commits its own fraction of capital, which is not the
        strategy's sizer or the strategy's fraction."""
        definition = self._position_sizer_registry.get("fixed_capital_fraction")
        return definition.factory(capital_fraction=self._benchmark_capital_fraction)
