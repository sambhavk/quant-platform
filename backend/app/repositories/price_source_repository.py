"""The only outbound network boundary (S-6.2). A vendor returns a frame in one
fixed shape, so no caller adapts to a vendor's quirks."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import pandas as pd

from app.domain.market.timeframe import Timeframe


class PriceSourceRepository(ABC):
    @property
    @abstractmethod
    def vendor_key(self) -> str: ...

    @property
    @abstractmethod
    def supported_timeframes(self) -> tuple[Timeframe, ...]: ...

    @abstractmethod
    def fetch_bars(
        self,
        vendor_symbol: str,
        timeframe: Timeframe,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """Indexed by a timezone-naive DatetimeIndex named `date`, with float
        columns open, high, low, close, volume, sorted ascending and free of
        duplicate index entries."""
