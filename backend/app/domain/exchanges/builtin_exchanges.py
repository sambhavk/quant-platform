"""The single call site that populates ExchangeRegistry. A second venue is one
import and one register call here, and no edit anywhere else (S-24.1)."""

from __future__ import annotations

from app.domain.exchanges.exchange_registry import ExchangeRegistry
from app.domain.exchanges.exchange_settings import ExchangeSettings
from app.domain.exchanges.nse_exchange_adapter import NseExchangeAdapter


def register_builtin_exchanges(registry: ExchangeRegistry, nse: ExchangeSettings) -> None:
    registry.register(NseExchangeAdapter(nse))
