"""Bar timeframes (S-24.3). A closed enum on purpose: a timeframe is a fixed
set of meanings. The extension point is the repository per timeframe, not the
value set."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - import cycle guard only
    from app.domain.exchanges.exchange_adapter import ExchangeAdapter

MINUTES_PER_TRADING_DAY = 375  # NSE cash session, kept for the intraday member


class Timeframe(StrEnum):
    DAILY = "1d"

    def bars_per_year(self, exchange: ExchangeAdapter) -> int:
        """Annualization factor. Read from the exchange, never from a constant
        252, so a second venue annualizes with its own session count."""
        if self is Timeframe.DAILY:
            return exchange.trading_days_per_year
        raise NotImplementedError(f"no bars_per_year rule for {self.value}")
