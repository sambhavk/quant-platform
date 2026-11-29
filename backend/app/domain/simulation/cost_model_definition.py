"""One cost model's catalog entry (S-24.12).

exchange_keys is what for_exchange filters on and what CostModelFactory
rejects a mismatched venue against; config_model is what a run's
cost_model_overrides are validated through.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.domain.simulation.cost_model import CostModel
from app.domain.simulation.cost_model_config import CostModelConfig


@dataclass(frozen=True, slots=True)
class CostModelDefinition:
    key: str
    label: str
    exchange_keys: tuple[str, ...]
    config_model: type[CostModelConfig]
    builder: Callable[..., CostModel]
