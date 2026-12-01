"""An in-memory PriceSourceRepository.

PriceSourceRepository is the only mock permitted at any level (S-17): Yahoo
Finance publishes no sandbox and no fixed dataset, so a real call would make
every case non-deterministic and network-dependent. This is a hand-written
fake, not a mock object.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from app.constants.market import VENDOR_KEY_YFINANCE
from app.domain.market.timeframe import Timeframe
from app.exceptions.price_download_error import PriceDownloadError
from app.repositories.price_source_repository import PriceSourceRepository


class FakePriceSourceRepository(PriceSourceRepository):
    def __init__(
        self,
        frames: dict[str, pd.DataFrame],
        vendor_key: str = VENDOR_KEY_YFINANCE,
        failure: Exception | None = None,
    ) -> None:
        self._frames = frames
        self._vendor_key = vendor_key
        self._failure = failure
        self.calls: list[tuple[str, date, date]] = []

    @property
    def vendor_key(self) -> str:
        return self._vendor_key

    @property
    def supported_timeframes(self) -> tuple[Timeframe, ...]:
        return (Timeframe.DAILY,)

    def fetch_bars(
        self,
        vendor_symbol: str,
        timeframe: Timeframe,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        del timeframe
        self.calls.append((vendor_symbol, start_date, end_date))
        if self._failure is not None:
            raise self._failure
        if vendor_symbol not in self._frames:
            # What the real adapter does with a ticker the vendor has never
            # heard of: the download comes back with no price columns, which
            # is a download failure rather than an empty series.
            raise PriceDownloadError(details={"vendor_symbol": vendor_symbol})
        frame = self._frames[vendor_symbol]
        mask = (frame.index >= pd.Timestamp(start_date)) & (frame.index <= pd.Timestamp(end_date))
        return frame.loc[mask].copy()
