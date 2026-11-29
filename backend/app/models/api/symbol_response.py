"""One symbol as the API returns it (S-8.2)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.api.symbol_record import SymbolRecord


class SymbolResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    symbol: str
    vendor_symbol: str
    exchange: str
    vendor_key: str
    instrument_kind: str
    is_active: bool
    name: str | None = None
    listed_on: date | None = None

    @classmethod
    def from_record(cls, record: SymbolRecord) -> SymbolResponse:
        return cls(
            id=record.id or 0,
            symbol=record.symbol,
            vendor_symbol=record.vendor_symbol,
            exchange=record.exchange_key,
            vendor_key=record.vendor_key,
            instrument_kind=record.instrument_kind,
            is_active=record.is_active,
            name=record.name,
            listed_on=record.listed_on,
        )
