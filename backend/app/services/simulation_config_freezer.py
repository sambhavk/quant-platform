"""Freezes the rest of a run's configuration at the moment it is built.

The run row already records which keys were chosen - cost model, impact model,
sizer, benchmark policy. What it could not say is what those keys resolved to:
the round lot the sizer used, the execution delay the trades were entered
after, the impact parameters the cost model was built with, the benchmark it
was measured against, the indicator configurations it read and the artifact it
loaded. The benchmark is the symbol the strategy trades, and recording it per
run is what keeps an older run readable after that choice changes. A run read a
year later needs all six, and none of them can be recovered from the keys once
a default or a configuration has moved on.

Resolved by the same objects the simulation itself resolves with - the cost
model factory's own parse and the shared sizer resolution - so the document
records what ran rather than what a second parser would work out today.
"""

from __future__ import annotations

from decimal import Decimal

from app.constants.simulation import DEFAULT_ROUND_LOT, PARAMETER_ROUND_LOT
from app.domain.simulation.cost_model_factory import CostModelFactory
from app.domain.simulation.position_sizer_registry import PositionSizerRegistry
from app.models.api.backtest_request import BacktestRequest
from app.models.api.frozen_simulation_config import FrozenSimulationConfig
from app.services.sizer_parameter_resolution import resolve_sizer_parameters


class SimulationConfigFreezer:
    def __init__(
        self,
        cost_model_factory: CostModelFactory,
        position_sizer_registry: PositionSizerRegistry,
        execution_delay_sessions: int,
    ) -> None:
        self._cost_model_factory = cost_model_factory
        self._position_sizer_registry = position_sizer_registry
        self._execution_delay_sessions = execution_delay_sessions

    def freeze(
        self,
        request: BacktestRequest,
        traded_symbol: str,
        indicator_config_ids: tuple[int, ...],
        trained_model_sha256: str | None,
    ) -> FrozenSimulationConfig:
        cost_config = self._cost_model_factory.parse_config(
            request.cost_model_key, request.cost_model_overrides
        )
        return FrozenSimulationConfig(
            round_lot=self._round_lot(request),
            execution_delay_sessions=self._execution_delay_sessions,
            impact_model_key=cost_config.impact_model_key,
            impact_model_parameters=cost_config.impact_parameters,
            benchmark_symbol=traded_symbol,
            indicator_config_ids=list(indicator_config_ids),
            trained_model_sha256=trained_model_sha256,
        )

    def _round_lot(self, request: BacktestRequest) -> int:
        """Resolved through the sizer's own declared parameters, as the sizer
        itself resolves them, so a round lot left at its default is still
        recorded. A sizer that declares no round lot - one that sizes in
        shares - leaves the platform default standing."""
        definition = self._position_sizer_registry.get(request.position_sizer_key)
        resolved = resolve_sizer_parameters(definition, request.position_sizer_parameters)
        return int(Decimal(str(resolved.get(PARAMETER_ROUND_LOT, DEFAULT_ROUND_LOT))))
