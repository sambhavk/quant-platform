"""A symbol repository that answers one lookup and records nothing else."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from app.models.api.symbol_record import SymbolRecord
from app.repositories.symbol_repository import SymbolRepository


class RecordingSymbolRepository(SymbolRepository):
    """Holds the one record a lookup by ticker returns, or None for a ticker
    that was never resolved. Every other method raises: a case that reaches one
    has stopped being about the service under test."""

    def __init__(self, record: SymbolRecord | None) -> None:
        self._record = record

    def create(self, record: SymbolRecord) -> SymbolRecord:
        raise NotImplementedError

    def find_by_symbol(self, exchange_key: str, symbol: str) -> SymbolRecord | None:
        del exchange_key, symbol
        return self._record

    def get(self, symbol_id: int) -> SymbolRecord:
        raise NotImplementedError

    def delete(self, symbol_id: int) -> None:
        raise NotImplementedError

    def list_symbols(
        self,
        limit: int,
        offset: int,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> tuple[SymbolRecord, ...]:
        raise NotImplementedError

    def list_tickers(self, symbol_ids: Sequence[int]) -> dict[int, str]:
        raise NotImplementedError

    def count_strategies_by_symbol(self, symbol_ids: Sequence[int]) -> dict[int, int]:
        raise NotImplementedError

    def touch_last_used_by_id(self, symbol_id: int, moment: datetime) -> None:
        raise NotImplementedError

    def touch_last_used(self, symbol: str, moment: datetime) -> None:
        raise NotImplementedError

    def count_symbols(self, is_active: bool | None = None, search: str | None = None) -> int:
        raise NotImplementedError
