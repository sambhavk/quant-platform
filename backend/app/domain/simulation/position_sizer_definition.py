"""One position sizer's catalog entry (S-24.14)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.domain.indicators.parameter_spec import ParameterSpec
from app.domain.simulation.position_sizer import PositionSizer


@dataclass(frozen=True, slots=True)
class PositionSizerDefinition:
    key: str
    label: str
    factory: Callable[..., PositionSizer]
    parameters: tuple[ParameterSpec, ...]
