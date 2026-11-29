"""Impact as a flat fraction of notional: the ML4T abs(value) * impact rule
(S-6.12, S-25.4)."""

from __future__ import annotations

from decimal import Decimal

from app.constants.simulation import IMPACT_MODEL_KEY_PROPORTIONAL
from app.domain.simulation.impact_model import ImpactModel
from app.domain.simulation.money import notional


class ProportionalImpactModel(ImpactModel):
    def __init__(self, impact_fraction: Decimal) -> None:
        self._impact_fraction = impact_fraction

    @property
    def key(self) -> str:
        return IMPACT_MODEL_KEY_PROPORTIONAL

    def charge(self, shares: int, price: float) -> Decimal:
        return abs(notional(shares, price)) * self._impact_fraction
