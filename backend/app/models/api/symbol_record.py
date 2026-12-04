"""One symbols row as the repository and the API exchange it.

The same record travels in both directions: a caller creating a symbol leaves
`id` unset and the repository fills it in. `exchange_key` rather than
`exchange_id` because a caller names the venue by its registry key and never
by a surrogate identifier.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from app.constants.market import INSTRUMENT_KIND_EQUITY


@dataclass(frozen=True, slots=True)
class SymbolRecord:
    symbol: str
    vendor_symbol: str
    exchange_key: str
    vendor_key: str
    instrument_kind: str = INSTRUMENT_KIND_EQUITY
    name: str | None = None
    listed_on: date | None = None
    is_active: bool = True
    id: int | None = None
    created_at: datetime | None = None
    # When a screen last plotted or ran this ticker, which no other column can
    # answer: a bar's dates say when the market traded, not when anyone
    # looked. None means never used since it was resolved.
    last_used_at: datetime | None = None
