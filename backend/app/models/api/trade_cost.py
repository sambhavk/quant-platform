"""The itemized charge for one order (S-6.12).

Every component is quantized to COST_DECIMAL_PLACES with ROUND_HALF_UP in one
place, from_components, so no cost model carries its own rounding rule and the
total can never disagree with the sum of the lines a user is shown.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.constants.simulation import COST_DECIMAL_PLACES

COST_QUANTUM = Decimal(1).scaleb(-COST_DECIMAL_PLACES)
NO_CHARGE = Decimal(0)


def quantize_cost(amount: Decimal) -> Decimal:
    return amount.quantize(COST_QUANTUM, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class TradeCost:
    brokerage: Decimal
    securities_transaction_tax: Decimal
    exchange_transaction_charge: Decimal
    sebi_turnover_fee: Decimal
    stamp_duty: Decimal
    goods_and_services_tax: Decimal
    depository_charge: Decimal
    impact: Decimal
    total: Decimal

    @classmethod
    def from_components(
        cls,
        *,
        brokerage: Decimal = NO_CHARGE,
        securities_transaction_tax: Decimal = NO_CHARGE,
        exchange_transaction_charge: Decimal = NO_CHARGE,
        sebi_turnover_fee: Decimal = NO_CHARGE,
        stamp_duty: Decimal = NO_CHARGE,
        goods_and_services_tax: Decimal = NO_CHARGE,
        depository_charge: Decimal = NO_CHARGE,
        impact: Decimal = NO_CHARGE,
    ) -> TradeCost:
        lines = {
            "brokerage": quantize_cost(brokerage),
            "securities_transaction_tax": quantize_cost(securities_transaction_tax),
            "exchange_transaction_charge": quantize_cost(exchange_transaction_charge),
            "sebi_turnover_fee": quantize_cost(sebi_turnover_fee),
            "stamp_duty": quantize_cost(stamp_duty),
            "goods_and_services_tax": quantize_cost(goods_and_services_tax),
            "depository_charge": quantize_cost(depository_charge),
            "impact": quantize_cost(impact),
        }
        return cls(**lines, total=quantize_cost(sum(lines.values(), NO_CHARGE)))
