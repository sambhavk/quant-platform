"""India cash-segment delivery costs (S-6.12).

Impact arrives as an ImpactModel rather than a bare fraction, so replacing
the Phase 1 proportional rule with a size-aware one is one new file and one
registration line with no change to this model, which is the extensibility
S-6.12 claims for it.
"""

from __future__ import annotations

from app.constants.simulation import (
    COST_MODEL_KEY_INDIA_EQUITY,
    TRADE_SIDE_BUY,
    TRADE_SIDE_SELL,
)
from app.domain.simulation.cost_model import CostModel, TradeSide
from app.domain.simulation.impact_model import ImpactModel
from app.domain.simulation.money import notional
from app.models.api.india_cost_rates import IndiaCostRates
from app.models.api.trade_cost import NO_CHARGE, TradeCost


class IndiaEquityCostModel(CostModel):
    def __init__(
        self,
        rates: IndiaCostRates,
        impact_model: ImpactModel,
        exchange_keys: tuple[str, ...],
    ) -> None:
        self._rates = rates
        self._impact_model = impact_model
        self._exchange_keys = exchange_keys

    @property
    def key(self) -> str:
        return COST_MODEL_KEY_INDIA_EQUITY

    @property
    def exchange_keys(self) -> tuple[str, ...]:
        return self._exchange_keys

    def charge(self, side: TradeSide, shares: int, price: float) -> TradeCost:
        self._require_chargeable_shares(side, shares)
        rates = self._rates
        turnover = notional(shares, price)
        brokerage = min(turnover * rates.brokerage_fraction, rates.brokerage_cap_per_order)
        exchange_transaction_charge = turnover * rates.exchange_transaction_charge_fraction
        sebi_turnover_fee = turnover * rates.sebi_turnover_fee_fraction
        taxable_charges = brokerage + exchange_transaction_charge + sebi_turnover_fee
        return TradeCost.from_components(
            brokerage=brokerage,
            securities_transaction_tax=turnover * rates.securities_transaction_tax_fraction,
            exchange_transaction_charge=exchange_transaction_charge,
            sebi_turnover_fee=sebi_turnover_fee,
            stamp_duty=(
                turnover * rates.stamp_duty_fraction_buy if side == TRADE_SIDE_BUY else NO_CHARGE
            ),
            goods_and_services_tax=taxable_charges * rates.goods_and_services_tax_fraction,
            depository_charge=(
                rates.depository_charge_per_sell_order if side == TRADE_SIDE_SELL else NO_CHARGE
            ),
            impact=self._impact_model.charge(shares, price),
        )
