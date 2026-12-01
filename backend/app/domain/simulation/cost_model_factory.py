"""Builds the cost model one run is charged under (S-6.12).

The factory is the only place that turns a key plus an overrides dictionary
into a CostModel, so the orchestrator holds no branch on which venue or which
impact rule a run selected.
"""

from __future__ import annotations

from typing import Any

from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.domain.simulation.cost_model import CostModel
from app.domain.simulation.cost_model_config import CostModelConfig
from app.domain.simulation.cost_model_registry import CostModelRegistry
from app.domain.simulation.impact_model import ImpactModel
from app.domain.simulation.impact_model_registry import ImpactModelRegistry
from app.exceptions.cost_model_not_available_for_exchange_error import (
    CostModelNotAvailableForExchangeError,
)


class CostModelFactory:
    def __init__(
        self, registry: CostModelRegistry, impact_model_registry: ImpactModelRegistry
    ) -> None:
        self._registry = registry
        self._impact_model_registry = impact_model_registry

    def create(self, key: str, overrides: dict[str, Any], exchange: ExchangeAdapter) -> CostModel:
        definition = self._registry.get(key)
        if exchange.key not in definition.exchange_keys:
            raise CostModelNotAvailableForExchangeError(
                details={
                    "cost_model_key": key,
                    "exchange_key": exchange.key,
                    "exchange_keys": list(definition.exchange_keys),
                }
            )
        config = self.parse_config(key, overrides)
        return definition.builder(
            config=config,
            impact_model=self._create_impact_model(
                config.impact_model_key, config.impact_parameters
            ),
            exchange_keys=definition.exchange_keys,
        )

    def parse_config(self, key: str, overrides: dict[str, Any]) -> CostModelConfig:
        """The cost model's own config, parsed through its own model. Public
        because the run row records what the overrides resolved to, and a
        second parser would let the record disagree with the simulation
        (S-25.2 G-7)."""
        return self._registry.get(key).config_model.model_validate(overrides)

    def _create_impact_model(self, key: str, parameters: dict[str, Any]) -> ImpactModel:
        definition = self._impact_model_registry.get(key)
        return definition.factory(**parameters)
