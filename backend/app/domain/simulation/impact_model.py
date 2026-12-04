"""The slippage half of a trade's cost.

Kept separate from the statutory schedule so a size-aware or spread-aware
model replaces it without either cost model changing.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal


class ImpactModel(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @abstractmethod
    def charge(self, shares: int, price: float) -> Decimal: ...
