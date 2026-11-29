"""How many shares one unit of target position is worth (S-6.11).

Separating sizing from the trade builder is what lets a volatility-target or
fixed-share rule arrive as one new file, with the delay and the diff idiom
unchanged (S-24.14).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal

from app.domain.indicators.parameter_spec import ParameterSpec


class PositionSizer(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @property
    @abstractmethod
    def parameters(self) -> tuple[ParameterSpec, ...]: ...

    @abstractmethod
    def shares_for_position(self, position: int, price: float, capital: Decimal) -> int:
        """The signed share count the position implies, including the sign of
        position itself, so a short target returns a negative count."""
