"""What one order costs (S-6.12).

A cost model owns both the statutory schedule and the market impact of a
venue, so the simulator charges a trade without knowing which venue it is on.
exchange_keys is what CostModelRegistry.for_exchange filters on.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from app.exceptions.invalid_trade_size_error import InvalidTradeSizeError
from app.models.api.trade_cost import TradeCost

TradeSide = Literal["buy", "sell"]
MINIMUM_CHARGEABLE_SHARES = 1


class CostModel(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @property
    @abstractmethod
    def exchange_keys(self) -> tuple[str, ...]: ...

    @abstractmethod
    def charge(self, side: TradeSide, shares: int, price: float) -> TradeCost: ...

    def _require_chargeable_shares(self, side: TradeSide, shares: int) -> None:
        """A cost model is charged the absolute size of a filled order, so a
        non-positive count means the caller lost the sign, not that the order
        was free."""
        if shares < MINIMUM_CHARGEABLE_SHARES:
            raise InvalidTradeSizeError(details={"side": side, "shares": shares})
