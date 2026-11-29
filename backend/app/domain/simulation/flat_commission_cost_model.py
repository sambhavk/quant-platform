"""The ML4T marketsimcode cost line, preserved exactly (S-6.12, S-25.4).

commission + abs(notional) * impact, and nothing else, so AC-sim-5 can
reproduce recorded course numbers. The flat commission is reported in the
brokerage line because that is what it models; every statutory line is zero,
because the US course market has none of them.
"""

from __future__ import annotations

from decimal import Decimal

from app.constants.simulation import COST_MODEL_KEY_FLAT_ML4T
from app.domain.simulation.cost_model import CostModel, TradeSide
from app.domain.simulation.impact_model import ImpactModel
from app.models.api.trade_cost import TradeCost


class FlatCommissionCostModel(CostModel):
    def __init__(
        self,
        commission: Decimal,
        impact_model: ImpactModel,
        exchange_keys: tuple[str, ...],
    ) -> None:
        self._commission = commission
        self._impact_model = impact_model
        self._exchange_keys = exchange_keys

    @property
    def key(self) -> str:
        return COST_MODEL_KEY_FLAT_ML4T

    @property
    def exchange_keys(self) -> tuple[str, ...]:
        return self._exchange_keys

    def charge(self, side: TradeSide, shares: int, price: float) -> TradeCost:
        self._require_chargeable_shares(side, shares)
        return TradeCost.from_components(
            brokerage=self._commission,
            impact=self._impact_model.charge(shares, price),
        )
