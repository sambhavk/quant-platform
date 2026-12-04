"""Yahoo Finance adapter. No other module imports yfinance.

Only the vendor symbol leaves the machine: no user identity, file path or
strategy content is ever sent, and no custom User-Agent carrying user data.
"""

from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Any

import pandas as pd
import yfinance

from app.constants.market import DATE_INDEX_NAME, PRICE_COLUMNS
from app.constants.price_adjustment import ADJUSTMENT_BASIS_AUTO_ADJUSTED
from app.domain.market.timeframe import Timeframe
from app.exceptions.price_download_error import PriceDownloadError
from app.exceptions.unsupported_timeframe_error import UnsupportedTimeframeError
from app.repositories.price_source_repository import PriceSourceRepository

VENDOR_KEY = "yfinance"
BACKOFF_BASE = 2
# The vendor adjusts for splits and dividends as of the moment of the call,
# so a frame carries no absolute basis - only "adjusted as of fetched_at".
# Every stored span records that, because two spans fetched either side of a
# corporate action do not belong on the same price scale.
AUTO_ADJUST = True
END_DATE_IS_EXCLUSIVE_BY = timedelta(days=1)


class YFinancePriceSourceRepository(PriceSourceRepository):
    def __init__(
        self,
        request_timeout_seconds: int,
        max_retries: int,
        retry_backoff_seconds: float,
    ) -> None:
        self._request_timeout_seconds = request_timeout_seconds
        self._max_retries = max_retries
        self._retry_backoff_seconds = retry_backoff_seconds

    @property
    def vendor_key(self) -> str:
        return VENDOR_KEY

    @property
    def supported_timeframes(self) -> tuple[Timeframe, ...]:
        return (Timeframe.DAILY,)

    @property
    def adjustment_basis(self) -> str:
        return ADJUSTMENT_BASIS_AUTO_ADJUSTED

    def fetch_bars(
        self,
        vendor_symbol: str,
        timeframe: Timeframe,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        if timeframe not in self.supported_timeframes:
            raise UnsupportedTimeframeError(
                details={"timeframe": str(timeframe), "vendor_key": self.vendor_key}
            )
        raw = self._download_with_retries(vendor_symbol, start_date, end_date)
        frame = self._normalize(raw)
        self._reject_impossible_rows(frame, vendor_symbol)
        return frame

    def _download_with_retries(
        self, vendor_symbol: str, start_date: date, end_date: date
    ) -> pd.DataFrame:
        last_failure: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return self._download(vendor_symbol, start_date, end_date)
            except Exception as failure:  # the vendor raises a wide family
                last_failure = failure
                if attempt < self._max_retries:
                    time.sleep(self._retry_backoff_seconds * BACKOFF_BASE**attempt)
        raise PriceDownloadError(
            details={
                "vendor_symbol": vendor_symbol,
                "attempts": self._max_retries + 1,
                "reason": str(last_failure),
            }
        )

    def _download(self, vendor_symbol: str, start_date: date, end_date: date) -> pd.DataFrame:
        downloaded: Any = yfinance.download(
            vendor_symbol,
            start=start_date,
            end=end_date + END_DATE_IS_EXCLUSIVE_BY,
            interval=str(Timeframe.DAILY),
            auto_adjust=AUTO_ADJUST,
            progress=False,
            threads=False,
            timeout=self._request_timeout_seconds,
        )
        if not isinstance(downloaded, pd.DataFrame):
            raise PriceDownloadError(details={"vendor_symbol": vendor_symbol, "reason": "no frame"})
        return downloaded

    @staticmethod
    def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
        frame = raw.copy()
        if isinstance(frame.columns, pd.MultiIndex):
            frame.columns = frame.columns.get_level_values(0)
        frame.columns = [str(column).lower().replace(" ", "_") for column in frame.columns]
        missing = [column for column in PRICE_COLUMNS if column not in frame.columns]
        if missing:
            raise PriceDownloadError(details={"missing_columns": missing})
        frame = frame.loc[:, list(PRICE_COLUMNS)]
        frame = frame.dropna(subset=["close"])
        frame.index = pd.DatetimeIndex(pd.to_datetime(frame.index)).tz_localize(None)
        frame.index.name = DATE_INDEX_NAME
        frame = frame[~frame.index.duplicated(keep="last")].sort_index()
        return frame.astype(float)

    @staticmethod
    def _reject_impossible_rows(frame: pd.DataFrame, vendor_symbol: str) -> None:
        """A vendor row that cannot be a price is a download failure, named by
        its date, not a row to store and discover later."""
        non_positive = frame[(frame[["open", "high", "low", "close"]] <= 0).any(axis=1)]
        inverted = frame[frame["high"] < frame["low"]]
        negative_volume = frame[frame["volume"] < 0]
        for offending, reason in (
            (non_positive, "non_positive_price"),
            (inverted, "high_below_low"),
            (negative_volume, "negative_volume"),
        ):
            if not offending.empty:
                raise PriceDownloadError(
                    details={
                        "vendor_symbol": vendor_symbol,
                        "reason": reason,
                        "trade_date": str(offending.index[0].date()),
                    }
                )
