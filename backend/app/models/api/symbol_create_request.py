"""What POST /api/symbols accepts (S-8.2).

`exchange_key` and `vendor_key` are optional because their defaults belong to
the installation's settings, not to this model; a null `vendor_symbol` is
derived by the exchange adapter.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.constants.market import INSTRUMENT_KIND_EQUITY


class SymbolCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)
    exchange_key: str | None = Field(default=None, min_length=1)
    vendor_key: str | None = Field(default=None, min_length=1)
    vendor_symbol: str | None = Field(default=None, min_length=1)
    name: str | None = Field(default=None, min_length=1)
    instrument_kind: str = Field(default=INSTRUMENT_KIND_EQUITY, min_length=1)
    listed_on: date | None = None
