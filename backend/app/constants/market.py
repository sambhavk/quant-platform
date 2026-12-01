"""Venue-neutral market-data constants (S-11.2). Venue-specific literals live
in app/constants/exchanges/<venue>.py and are read only by that venue's
adapter."""

from __future__ import annotations

from datetime import date
from typing import Final

MAX_LISTING_LAG_ROWS: Final = 10
PRICE_COLUMNS: Final[tuple[str, ...]] = ("open", "high", "low", "close", "volume")
CLOSE_COLUMN: Final = "close"
DATE_INDEX_NAME: Final = "date"
EARLIEST_SUPPORTED_DATE: Final = date(2005, 1, 1)

# Syncing the calendar for exactly the span asked for is not enough: "covered"
# means a stored session on or before the start and one on or after the end, so
# a span that opens on a holiday would still be short. These pad the sync.
CALENDAR_SYNC_MARGIN_DAYS: Final = 30
# Calendar days to reach back per session of warmup asked for. A week holds
# five sessions; the excess absorbs public holidays.
CALENDAR_DAYS_PER_SESSION: Final = 2

INSTRUMENT_KIND_EQUITY: Final = "equity"
INSTRUMENT_KIND_INDEX: Final = "index"
INSTRUMENT_KINDS: Final[tuple[str, ...]] = (INSTRUMENT_KIND_EQUITY, INSTRUMENT_KIND_INDEX)

TIMEFRAME_DAILY: Final = "1d"
VENDOR_KEY_YFINANCE: Final = "yfinance"

# The run periods (S-6.21). A closed design domain, not a plugin key: it keeps
# its database CHECK and a fourth value would change what every stored run
# means (S-24.18).
PERIOD_TRAINING: Final = "training"
PERIOD_VALIDATION: Final = "validation"
PERIOD_TEST: Final = "test"
ORDERED_PERIODS: Final[tuple[str, ...]] = (PERIOD_TRAINING, PERIOD_VALIDATION, PERIOD_TEST)

# How far back symbol resolution asks the vendor before deciding a ticker does
# not exist (S-25.2 G-2). Long enough to clear a holiday stretch, short enough
# that the one network call on a request path stays one call.
SYMBOL_PROBE_DAYS: Final = 30
