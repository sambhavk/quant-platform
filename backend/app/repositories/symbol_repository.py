"""The symbols table (S-7.1, S-8.2).

Separate from BarRepository: that one is keyed by timeframe and owns bars and
the calendar, while the symbol universe is one table shared by every
timeframe.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.symbol_record import SymbolRecord


class SymbolRepository(ABC):
    @abstractmethod
    def create(self, record: SymbolRecord) -> SymbolRecord:
        """Raises UnknownExchangeError when the venue has no row, and
        SymbolExistsError when the venue already carries that symbol."""

    @abstractmethod
    def get(self, symbol_id: int) -> SymbolRecord:
        """Raises UnknownSymbolError when the id resolves to no row."""

    @abstractmethod
    def delete(self, symbol_id: int) -> None:
        """Raises UnknownSymbolError when the id resolves to no row, and
        SymbolInUseError when a strategy still references it."""

    @abstractmethod
    def list_symbols(
        self,
        limit: int,
        offset: int,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> tuple[SymbolRecord, ...]:
        """Ordered by symbol. `search` matches the ticker or the name."""

    @abstractmethod
    def count_symbols(self, is_active: bool | None = None, search: str | None = None) -> int: ...
