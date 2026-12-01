"""The symbols table (S-7.1, S-8.2).

Separate from BarRepository: that one is keyed by timeframe and owns bars and
the calendar, while the symbol universe is one table shared by every
timeframe.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import datetime

from app.models.api.symbol_record import SymbolRecord


class SymbolRepository(ABC):
    @abstractmethod
    def create(self, record: SymbolRecord) -> SymbolRecord:
        """Raises UnknownExchangeError when the venue has no row, and
        SymbolExistsError when the venue already carries that symbol."""

    @abstractmethod
    def find_by_symbol(self, exchange_key: str, symbol: str) -> SymbolRecord | None:
        """The venue's row for that ticker, or None when the venue has never
        carried it. None rather than an exception because resolution's normal
        case is a ticker nobody has opened before (S-25.2 G-2)."""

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
    def list_tickers(self, symbol_ids: Sequence[int]) -> dict[int, str]:
        """The ticker of each of those ids, keyed by id. One read, because a
        job row names symbol ids and the Jobs screen prints tickers
        (S-25.2 G-6)."""

    @abstractmethod
    def count_strategies_by_symbol(self, symbol_ids: Sequence[int]) -> dict[int, int]:
        """How many strategies reference each of those symbols, keyed by symbol
        id. One read for a whole page; a symbol no strategy references is
        absent rather than zero (S-25.2 G-3)."""

    @abstractmethod
    def touch_last_used_by_id(self, symbol_id: int, moment: datetime) -> None:
        """Records use of the one row that id names. Preferred wherever the
        caller already holds the id, because the ticker is unique only within
        an exchange (S-25.2 G-3)."""

    @abstractmethod
    def touch_last_used(self, symbol: str, moment: datetime) -> None:
        """Records use by ticker, for the one caller that has no id: a fetch
        plan names a symbol that may never have been stored. Silent when the
        ticker matches no row, because a missing row is not a reason to fail a
        plot."""

    @abstractmethod
    def count_symbols(self, is_active: bool | None = None, search: str | None = None) -> int: ...
