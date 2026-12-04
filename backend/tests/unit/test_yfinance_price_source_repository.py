"""yfinance.download is stubbed at this class boundary and nowhere deeper: it
is the only network stub the plan permits, because the vendor publishes no
sandbox and no fixed dataset."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import pytest

from app.constants.price_adjustment import ADJUSTMENT_BASIS_AUTO_ADJUSTED
from app.domain.market.timeframe import Timeframe
from app.exceptions.price_download_error import PriceDownloadError
from app.repositories.yfinance_price_source_repository import (
    YFinancePriceSourceRepository,
)
from tests.support.price_frames import (
    RELIANCE_60D,
    RELIANCE_60D_HIGH_BELOW_LOW,
    as_vendor_frame,
    load_price_frame,
)

VENDOR_SYMBOL = "RELIANCE.NS"
START = date(2024, 1, 1)
END = date(2024, 3, 22)
NO_BACKOFF = 0.001


@pytest.fixture
def repository() -> YFinancePriceSourceRepository:
    return YFinancePriceSourceRepository(
        request_timeout_seconds=1, max_retries=2, retry_backoff_seconds=NO_BACKOFF
    )


def _stub_download(monkeypatch: pytest.MonkeyPatch, result: Any) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def fake_download(symbol: str, **kwargs: Any) -> Any:
        calls.append({"symbol": symbol, **kwargs})
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(
        "app.repositories.yfinance_price_source_repository.yfinance.download", fake_download
    )
    return calls


def test_fetch_bars_returns_the_declared_frame_shape(
    repository: YFinancePriceSourceRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _stub_download(monkeypatch, as_vendor_frame(load_price_frame(RELIANCE_60D)))

    frame = repository.fetch_bars(VENDOR_SYMBOL, Timeframe.DAILY, START, END)

    assert list(frame.columns) == ["open", "high", "low", "close", "volume"]
    assert frame.index.name == "date"
    assert isinstance(frame.index, pd.DatetimeIndex)
    assert frame.index.tz is None
    assert frame.index.is_monotonic_increasing
    assert not frame.index.has_duplicates
    assert len(frame) == 60
    assert calls[0]["end"] == END + pd.Timedelta(days=1), "the vendor's end bound is exclusive"
    assert calls[0]["auto_adjust"] is True


def test_multi_index_columns_are_flattened(
    repository: YFinancePriceSourceRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    frame = as_vendor_frame(load_price_frame(RELIANCE_60D))
    frame.columns = pd.MultiIndex.from_product([frame.columns, [VENDOR_SYMBOL]])
    _stub_download(monkeypatch, frame)

    result = repository.fetch_bars(VENDOR_SYMBOL, Timeframe.DAILY, START, END)

    assert list(result.columns) == ["open", "high", "low", "close", "volume"]


def test_high_below_low_is_rejected_naming_the_date(
    repository: YFinancePriceSourceRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub_download(monkeypatch, as_vendor_frame(load_price_frame(RELIANCE_60D_HIGH_BELOW_LOW)))

    with pytest.raises(PriceDownloadError) as raised:
        repository.fetch_bars(VENDOR_SYMBOL, Timeframe.DAILY, START, END)

    assert raised.value.error_code == "ERR_PRICE_DOWNLOAD_FAILED"
    assert raised.value.details["trade_date"] == "2024-03-05"
    assert raised.value.details["reason"] == "high_below_low"


def test_a_non_positive_price_is_rejected(
    repository: YFinancePriceSourceRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    frame = load_price_frame(RELIANCE_60D)
    frame.iloc[3, frame.columns.get_loc("low")] = 0.0
    _stub_download(monkeypatch, as_vendor_frame(frame))

    with pytest.raises(PriceDownloadError) as raised:
        repository.fetch_bars(VENDOR_SYMBOL, Timeframe.DAILY, START, END)

    assert raised.value.details["reason"] == "non_positive_price"


def test_the_vendor_is_retried_then_the_failure_is_typed(
    repository: YFinancePriceSourceRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _stub_download(monkeypatch, TimeoutError("vendor timeout"))

    with pytest.raises(PriceDownloadError) as raised:
        repository.fetch_bars(VENDOR_SYMBOL, Timeframe.DAILY, START, END)

    assert len(calls) == 3, "one attempt plus max_retries"
    assert raised.value.details["attempts"] == 3
    assert "vendor timeout" in raised.value.details["reason"]


def test_an_unsupported_timeframe_is_rejected_before_any_call(
    repository: YFinancePriceSourceRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = _stub_download(monkeypatch, as_vendor_frame(load_price_frame(RELIANCE_60D)))
    unsupported = "5m"

    with pytest.raises(Exception, match="ERR_UNSUPPORTED_TIMEFRAME"):
        repository.fetch_bars(VENDOR_SYMBOL, unsupported, START, END)  # type: ignore[arg-type]

    assert calls == [], "no request leaves the machine for a timeframe the vendor cannot serve"


def test_the_adapter_declares_the_basis_its_frames_arrive_on(
    repository: YFinancePriceSourceRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The adapter asks for auto-adjusted prices, so a span fetched through it
    is adjusted as of the moment of the call - the fact a stored span has to
    record for a later basis change to be knowable."""
    calls = _stub_download(monkeypatch, as_vendor_frame(load_price_frame(RELIANCE_60D)))

    repository.fetch_bars(VENDOR_SYMBOL, Timeframe.DAILY, START, END)

    assert repository.adjustment_basis == ADJUSTMENT_BASIS_AUTO_ADJUSTED
    assert calls[0]["auto_adjust"] is True
