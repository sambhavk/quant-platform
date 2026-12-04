"""The single call site that populates CostModelRegistry.

Venue keys arrive as arguments rather than as imports: app.domain.simulation
must not read app.constants.exchanges (the import-linter contract), because
knowing which venue a cost model serves is the caller's job, not this
module's.
"""

from __future__ import annotations

from app.constants.simulation import (
    COST_MODEL_KEY_FLAT_COMMISSION,
    COST_MODEL_KEY_INDIA_EQUITY,
    COST_MODEL_LABEL_FLAT_COMMISSION,
    COST_MODEL_LABEL_INDIA_EQUITY,
)
from app.domain.simulation.cost_model import CostModel
from app.domain.simulation.cost_model_definition import CostModelDefinition
from app.domain.simulation.cost_model_registry import CostModelRegistry
from app.domain.simulation.flat_commission_cost_config import FlatCommissionCostConfig
from app.domain.simulation.flat_commission_cost_model import FlatCommissionCostModel
from app.domain.simulation.impact_model import ImpactModel
from app.domain.simulation.india_equity_cost_config import IndiaEquityCostConfig
from app.domain.simulation.india_equity_cost_model import IndiaEquityCostModel


def build_india_equity_cost_model(
    config: IndiaEquityCostConfig, impact_model: ImpactModel, exchange_keys: tuple[str, ...]
) -> CostModel:
    """The definition pairs this builder with its own config_model, so the
    concrete type is what the factory always hands it."""
    return IndiaEquityCostModel(config.rates, impact_model, exchange_keys)


def build_flat_commission_cost_model(
    config: FlatCommissionCostConfig, impact_model: ImpactModel, exchange_keys: tuple[str, ...]
) -> CostModel:
    return FlatCommissionCostModel(config.commission, impact_model, exchange_keys)


def register_builtin_cost_models(
    registry: CostModelRegistry,
    india_equity_exchange_keys: tuple[str, ...],
    parity_exchange_keys: tuple[str, ...],
) -> None:
    registry.register(
        CostModelDefinition(
            key=COST_MODEL_KEY_INDIA_EQUITY,
            label=COST_MODEL_LABEL_INDIA_EQUITY,
            exchange_keys=india_equity_exchange_keys,
            config_model=IndiaEquityCostConfig,
            builder=build_india_equity_cost_model,
        )
    )
    registry.register(
        CostModelDefinition(
            key=COST_MODEL_KEY_FLAT_COMMISSION,
            label=COST_MODEL_LABEL_FLAT_COMMISSION,
            exchange_keys=parity_exchange_keys,
            config_model=FlatCommissionCostConfig,
            builder=build_flat_commission_cost_model,
        )
    )
