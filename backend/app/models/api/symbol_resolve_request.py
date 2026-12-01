"""What POST /api/symbols/resolve accepts (S-25.2 G-2).

Only the ticker is required. The venue and the vendor default to the
installation's settings, and the vendor symbol is derived by the exchange
adapter rather than typed, because the locked UI has no field for it: a user
types RELIANCE, not RELIANCE.NS.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SymbolResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    symbol: str = Field(min_length=1)
    exchange_key: str | None = Field(default=None, min_length=1)
    vendor_key: str | None = Field(default=None, min_length=1)
