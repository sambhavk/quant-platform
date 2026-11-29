"""ExchangeRegistry (S-24.1). A key is only ever a dictionary lookup: it is
never interpolated into a module path, an import, a file path or SQL, which is
why an unknown key is a 404 rather than an import error (S-14)."""

from __future__ import annotations

from app.domain.exchanges.exchange_adapter import ExchangeAdapter
from app.exceptions.unknown_exchange_error import UnknownExchangeError


class ExchangeRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, ExchangeAdapter] = {}

    def register(self, adapter: ExchangeAdapter) -> None:
        self._adapters[adapter.key] = adapter

    def get(self, key: str) -> ExchangeAdapter:
        try:
            return self._adapters[key]
        except KeyError:
            raise UnknownExchangeError(details={"exchange_key": key}) from None

    def all(self) -> tuple[ExchangeAdapter, ...]:
        return tuple(self._adapters.values())


EXCHANGE_REGISTRY = ExchangeRegistry()
