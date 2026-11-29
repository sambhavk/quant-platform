"""S-6.12: the India cash-segment schedule, the ML4T flat line, the impact
model seam and the cost-model registry (AC-cost-1, AC-cost-2)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.constants.simulation import (
    COST_MODEL_KEY_FLAT_ML4T,
    COST_MODEL_KEY_INDIA_EQUITY,
    DEFAULT_IMPACT_FRACTION,
    FLAT_COMMISSION_ML4T,
    FLAT_IMPACT_ML4T,
    IMPACT_MODEL_KEY_PROPORTIONAL,
    PARAMETER_IMPACT_FRACTION,
    TRADE_SIDE_BUY,
    TRADE_SIDE_SELL,
)
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter
from app.domain.simulation.builtin_cost_models import register_builtin_cost_models
from app.domain.simulation.builtin_impact_models import register_builtin_impact_models
from app.domain.simulation.cost_model_factory import CostModelFactory
from app.domain.simulation.cost_model_registry import CostModelRegistry
from app.domain.simulation.flat_commission_cost_model import FlatCommissionCostModel
from app.domain.simulation.impact_model_registry import ImpactModelRegistry
from app.domain.simulation.india_equity_cost_model import IndiaEquityCostModel
from app.domain.simulation.proportional_impact_model import ProportionalImpactModel
from app.exceptions.cost_model_not_available_for_exchange_error import (
    CostModelNotAvailableForExchangeError,
)
from app.exceptions.invalid_trade_size_error import InvalidTradeSizeError
from app.exceptions.unknown_cost_model_error import UnknownCostModelError
from app.exceptions.unknown_impact_model_error import UnknownImpactModelError
from app.models.api.india_cost_rates import DEFAULT_INDIA_COST_RATES, IndiaCostRates

SHARES = 100
PRICE = 1000.0
TURNOVER = Decimal("100000")
OTHER_EXCHANGE_KEY = "NASDAQ"
FOREIGN_EXCHANGE_KEY = "BSE"
BENCHMARK_SYMBOL = "^NSEI"
TRADING_DAYS_PER_YEAR = 252
PARITY_EXCHANGE_KEYS = ("NSE", OTHER_EXCHANGE_KEY)


def india_model(exchange_keys: tuple[str, ...] = ("NSE",)) -> IndiaEquityCostModel:
    return IndiaEquityCostModel(
        DEFAULT_INDIA_COST_RATES,
        ProportionalImpactModel(DEFAULT_IMPACT_FRACTION),
        exchange_keys,
    )


def test_a_buy_itemizes_every_component_and_charges_stamp_duty() -> None:
    """AC-cost-1."""
    cost = india_model().charge(TRADE_SIDE_BUY, SHARES, PRICE)
    assert cost.brokerage == Decimal("20")
    assert cost.securities_transaction_tax == Decimal("100.0000")
    assert cost.exchange_transaction_charge == Decimal("2.9700")
    assert cost.sebi_turnover_fee == Decimal("0.1000")
    assert cost.stamp_duty == Decimal("15.0000")
    assert cost.goods_and_services_tax == Decimal("4.1526")
    assert cost.depository_charge == Decimal("0")
    assert cost.impact == Decimal("50.0000")
    assert cost.total == (
        cost.brokerage
        + cost.securities_transaction_tax
        + cost.exchange_transaction_charge
        + cost.sebi_turnover_fee
        + cost.stamp_duty
        + cost.goods_and_services_tax
        + cost.depository_charge
        + cost.impact
    )


def test_the_mirror_sell_drops_stamp_duty_and_adds_the_depository_charge() -> None:
    """AC-cost-2."""
    cost = india_model().charge(TRADE_SIDE_SELL, SHARES, PRICE)
    assert cost.stamp_duty == Decimal("0")
    assert cost.depository_charge == Decimal("13.5000")
    assert cost.securities_transaction_tax == Decimal("100.0000")


def test_brokerage_is_capped_per_order_but_uncapped_below_the_ceiling() -> None:
    small = india_model().charge(TRADE_SIDE_BUY, 1, 100.0)
    assert small.brokerage == Decimal("0.0300")
    assert india_model().charge(TRADE_SIDE_BUY, SHARES, PRICE).brokerage == Decimal("20")


def test_overridden_rates_change_the_charge_without_a_code_change() -> None:
    rates = IndiaCostRates(brokerage_cap_per_order=Decimal("100"))
    model = IndiaEquityCostModel(rates, ProportionalImpactModel(DEFAULT_IMPACT_FRACTION), ("NSE",))
    assert model.charge(TRADE_SIDE_BUY, SHARES, PRICE).brokerage == Decimal("30.0000")


@pytest.mark.parametrize("shares", [0, -1])
def test_a_non_positive_share_count_reaching_a_cost_model_raises(shares: int) -> None:
    with pytest.raises(InvalidTradeSizeError) as raised:
        india_model().charge(TRADE_SIDE_BUY, shares, PRICE)
    assert raised.value.error_code == "ERR_INVALID_TRADE_SIZE"
    with pytest.raises(InvalidTradeSizeError):
        flat_model().charge(TRADE_SIDE_BUY, shares, PRICE)


def flat_model() -> FlatCommissionCostModel:
    return FlatCommissionCostModel(
        FLAT_COMMISSION_ML4T, ProportionalImpactModel(FLAT_IMPACT_ML4T), PARITY_EXCHANGE_KEYS
    )


def test_the_flat_model_reproduces_the_ml4t_commission_plus_impact_line() -> None:
    cost = flat_model().charge(TRADE_SIDE_BUY, 1000, 40.0)
    assert cost.brokerage == FLAT_COMMISSION_ML4T
    assert cost.impact == Decimal("200.0000")
    assert cost.total == Decimal("209.9500")
    assert cost.securities_transaction_tax == Decimal("0")
    assert cost.stamp_duty == Decimal("0")


def test_the_flat_model_charges_a_sell_exactly_as_it_charges_a_buy() -> None:
    model = flat_model()
    assert model.charge(TRADE_SIDE_SELL, 1000, 40.0) == model.charge(TRADE_SIDE_BUY, 1000, 40.0)


def test_the_proportional_impact_model_is_a_fraction_of_absolute_notional() -> None:
    model = ProportionalImpactModel(FLAT_IMPACT_ML4T)
    assert model.key == IMPACT_MODEL_KEY_PROPORTIONAL
    assert model.charge(1000, 40.0) == Decimal("200.000")
    assert model.charge(-1000, 40.0) == Decimal("200.000")


def built_factory() -> CostModelFactory:
    cost_models = CostModelRegistry()
    register_builtin_cost_models(cost_models, ("NSE",), PARITY_EXCHANGE_KEYS)
    impact_models = ImpactModelRegistry()
    register_builtin_impact_models(impact_models)
    return CostModelFactory(cost_models, impact_models)


def test_the_factory_builds_the_india_model_for_the_nse_adapter(
    exchange_adapter: NseExchangeAdapter,
) -> None:
    model = built_factory().create(COST_MODEL_KEY_INDIA_EQUITY, {}, exchange_adapter)
    assert isinstance(model, IndiaEquityCostModel)
    assert model.charge(TRADE_SIDE_BUY, SHARES, PRICE).stamp_duty == Decimal("15.0000")


def test_the_factory_applies_rate_and_impact_overrides(
    exchange_adapter: NseExchangeAdapter,
) -> None:
    model = built_factory().create(
        COST_MODEL_KEY_INDIA_EQUITY,
        {
            "rates": {"brokerage_cap_per_order": "100"},
            "impact_parameters": {PARAMETER_IMPACT_FRACTION: "0"},
        },
        exchange_adapter,
    )
    cost = model.charge(TRADE_SIDE_BUY, SHARES, PRICE)
    assert cost.brokerage == Decimal("30.0000")
    assert cost.impact == Decimal("0")


def test_an_unregistered_cost_model_key_is_rejected(
    exchange_adapter: NseExchangeAdapter,
) -> None:
    with pytest.raises(UnknownCostModelError) as raised:
        built_factory().create("no_such_model", {}, exchange_adapter)
    assert raised.value.error_code == "ERR_UNKNOWN_COST_MODEL"


def test_a_cost_model_registered_for_another_venue_is_rejected() -> None:
    registry = CostModelRegistry()
    register_builtin_cost_models(registry, ("NSE",), (OTHER_EXCHANGE_KEY,))
    impact_models = ImpactModelRegistry()
    register_builtin_impact_models(impact_models)
    factory = CostModelFactory(registry, impact_models)

    class ForeignExchange(NseExchangeAdapter):
        @property
        def key(self) -> str:
            return FOREIGN_EXCHANGE_KEY

    settings = ExchangeSettings(
        calendar_source_symbol=BENCHMARK_SYMBOL,
        benchmark_symbol=BENCHMARK_SYMBOL,
        trading_days_per_year=TRADING_DAYS_PER_YEAR,
    )
    with pytest.raises(CostModelNotAvailableForExchangeError) as raised:
        factory.create(COST_MODEL_KEY_INDIA_EQUITY, {}, ForeignExchange(settings))
    assert raised.value.error_code == "ERR_COST_MODEL_NOT_FOR_EXCHANGE"


def test_an_unregistered_impact_model_key_is_rejected(
    exchange_adapter: NseExchangeAdapter,
) -> None:
    with pytest.raises(UnknownImpactModelError) as raised:
        built_factory().create(
            COST_MODEL_KEY_INDIA_EQUITY, {"impact_model_key": "no_such_impact"}, exchange_adapter
        )
    assert raised.value.error_code == "ERR_UNKNOWN_IMPACT_MODEL"


def test_for_exchange_filters_the_catalog_by_venue() -> None:
    registry = CostModelRegistry()
    register_builtin_cost_models(registry, ("NSE",), (OTHER_EXCHANGE_KEY,))
    assert {definition.key for definition in registry.for_exchange("NSE")} == {
        COST_MODEL_KEY_INDIA_EQUITY
    }
    assert {definition.key for definition in registry.for_exchange(OTHER_EXCHANGE_KEY)} == {
        COST_MODEL_KEY_FLAT_ML4T
    }
    assert registry.for_exchange(FOREIGN_EXCHANGE_KEY) == ()
