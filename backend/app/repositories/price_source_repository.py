"""The only outbound network boundary. A vendor returns a frame in one
fixed shape, so no caller adapts to a vendor's quirks."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import pandas as pd

from app.constants.price_adjustment import ADJUSTMENT_BASIS_UNKNOWN
from app.domain.market.timeframe import Timeframe


class PriceSourceRepository(ABC):
    @property
    @abstractmethod
    def vendor_key(self) -> str: ...

    @property
    @abstractmethod
    def supported_timeframes(self) -> tuple[Timeframe, ...]: ...

    @property
    def adjustment_basis(self) -> str:
        """Under which price-adjustment basis this vendor's frames come back,
        so a stored span can say what it was adjusted for.

        Concrete rather than abstract, and "unknown" by default: a vendor that
        has not been asked the question must read back as having no answer, not
        as having one that happens to be wrong.
        """
        return ADJUSTMENT_BASIS_UNKNOWN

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
