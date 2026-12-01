"""The Storage tab's bar inventory, and the one place bars are deleted
(S-25.2 G-6).

Resolving the ticker, refusing it while a strategy depends on it and deleting
its bars are three steps that must agree about which row they mean: the
symbols table is unique on (exchange, ticker), so a check scoped to one id and
a delete matched on the ticker alone are not about the same thing. They are
one service method for that reason, and the repository deletes by id.

Reclaiming space must not break a strategy. A strategy whose bars have gone is
one whose every later run fails on missing data, so the refusal is the point
of the endpoint and not a guard on it.
"""

from __future__ import annotations

from app.exceptions.symbol_in_use_error import SymbolInUseError
from app.exceptions.unknown_symbol_error import UnknownSymbolError
from app.models.api.bar_storage_response import BarStorageResponse
from app.repositories.bar_repository import BarRepository
from app.repositories.symbol_repository import SymbolRepository

NO_USERS = 0


class BarStorageService:
    def __init__(
        self,
        bar_repository: BarRepository,
        symbol_repository: SymbolRepository,
        default_exchange_key: str,
    ) -> None:
        self._bar_repository = bar_repository
        self._symbol_repository = symbol_repository
        self._default_exchange_key = default_exchange_key

    def list_rows(self, limit: int, offset: int) -> tuple[BarStorageResponse, ...]:
        return tuple(
            BarStorageResponse.from_row(row)
            for row in self._bar_repository.list_bar_storage(limit, offset)
        )

    def count_rows(self) -> int:
        return self._bar_repository.count_stored_symbols()

    def delete_bars(self, symbol: str) -> None:
        """Raises UnknownSymbolError when the venue has never carried the
        ticker, and SymbolInUseError while any strategy references it."""
        record = self._symbol_repository.find_by_symbol(self._default_exchange_key, symbol)
        if record is None or record.id is None:
            raise UnknownSymbolError(
                details={"symbol": symbol, "exchange_key": self._default_exchange_key}
            )
        in_use = self._symbol_repository.count_strategies_by_symbol([record.id]).get(
            record.id, NO_USERS
        )
        if in_use > NO_USERS:
            raise SymbolInUseError(details={"symbol": symbol, "used_by_strategy_count": in_use})
        self._bar_repository.delete_symbol_bars(record.id)
