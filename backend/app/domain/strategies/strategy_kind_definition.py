"""A catalog entry for one strategy kind (S-24.11).

`requires_training` is the flag the orchestrator, the search service and the
fit service branch on. None of them branches on `key`, which is what lets a
third kind arrive without touching them.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel

from app.domain.strategies.strategy import Strategy
from app.domain.strategies.strategy_build_context import StrategyBuildContext

StrategyBuilder = Callable[[StrategyBuildContext], Strategy]


@dataclass(frozen=True, slots=True)
class StrategyKindDefinition:
    key: str
    label: str
    config_model: type[BaseModel]
    builder: StrategyBuilder
    requires_training: bool
