"""A run's India cash-segment cost configuration (S-6.12)."""

from __future__ import annotations

from app.domain.simulation.cost_model_config import CostModelConfig
from app.models.api.india_cost_rates import DEFAULT_INDIA_COST_RATES, IndiaCostRates


class IndiaEquityCostConfig(CostModelConfig):
    rates: IndiaCostRates = DEFAULT_INDIA_COST_RATES
