"""The India cash-segment rate table one run was charged under (S-6.12).

A Pydantic model rather than a dataclass because it is also the cost model's
config_model: CostModelFactory validates a run's cost_model_overrides through
it, so an out-of-range rate is a 422 rather than a silent charge (S-8.6).
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.constants.simulation import (
    INDIA_BROKERAGE_CAP_PER_ORDER,
    INDIA_BROKERAGE_FRACTION,
    INDIA_DEPOSITORY_CHARGE_PER_SELL_ORDER,
    INDIA_EXCHANGE_TRANSACTION_CHARGE_FRACTION,
    INDIA_GOODS_AND_SERVICES_TAX_FRACTION,
    INDIA_SEBI_TURNOVER_FEE_FRACTION,
    INDIA_SECURITIES_TRANSACTION_TAX_FRACTION,
    INDIA_STAMP_DUTY_FRACTION_BUY,
)

NON_NEGATIVE = Decimal(0)


class IndiaCostRates(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    brokerage_fraction: Decimal = Field(default=INDIA_BROKERAGE_FRACTION, ge=NON_NEGATIVE)
    brokerage_cap_per_order: Decimal = Field(default=INDIA_BROKERAGE_CAP_PER_ORDER, ge=NON_NEGATIVE)
    securities_transaction_tax_fraction: Decimal = Field(
        default=INDIA_SECURITIES_TRANSACTION_TAX_FRACTION, ge=NON_NEGATIVE
    )
    exchange_transaction_charge_fraction: Decimal = Field(
        default=INDIA_EXCHANGE_TRANSACTION_CHARGE_FRACTION, ge=NON_NEGATIVE
    )
    sebi_turnover_fee_fraction: Decimal = Field(
        default=INDIA_SEBI_TURNOVER_FEE_FRACTION, ge=NON_NEGATIVE
    )
    stamp_duty_fraction_buy: Decimal = Field(default=INDIA_STAMP_DUTY_FRACTION_BUY, ge=NON_NEGATIVE)
    goods_and_services_tax_fraction: Decimal = Field(
        default=INDIA_GOODS_AND_SERVICES_TAX_FRACTION, ge=NON_NEGATIVE
    )
    depository_charge_per_sell_order: Decimal = Field(
        default=INDIA_DEPOSITORY_CHARGE_PER_SELL_ORDER, ge=NON_NEGATIVE
    )


DEFAULT_INDIA_COST_RATES = IndiaCostRates()
