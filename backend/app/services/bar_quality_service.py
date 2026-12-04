"""How much of a window's stored history is real rather than carried.

Ingestion marks a session the vendor did not supply with the previous real
close and sets is_filled, which keeps an indicator continuous and leaves every
later reader unable to tell the difference. The flag was written and never
read: no response carried it, so a run whose window was half invented scored
and reported exactly like one that was fetched in full.

The counts are derived on read rather than frozen onto the run row. A run
already written cannot be given a number it never recorded, and backfilling
one would be inventing it; what the bars say now is a true statement about the
bars now, and the screen says so. A window with nothing stored for it has no
answer at all and reports none, because zero carried bars out of zero bars
reads as a clean window.
"""

from __future__ import annotations

from datetime import date

from app.models.api.bar_quality import BarQuality
from app.repositories.bar_repository import BarRepository
from app.services.trading_calendar_service import TradingCalendarService

NO_BARS = 0


class BarQualityService:
    def __init__(
        self, bar_repository: BarRepository, calendar_service: TradingCalendarService
    ) -> None:
        self._bar_repository = bar_repository
        self._calendar_service = calendar_service

    def for_window(self, symbol: str, start_date: date, end_date: date) -> BarQuality | None:
        """None when the window holds no stored bar - an unknown ticker, or a
        span nobody has fetched. Counting is pointless then, and a zero would
        be read as a window with nothing wrong with it."""
        bar_count = self._bar_repository.count_bars(symbol, start_date, end_date)
        if bar_count == NO_BARS:
            return None
        return BarQuality(
            session_count=len(self._calendar_service.get_trading_days(start_date, end_date)),
            bar_count=bar_count,
            filled_bar_count=self._bar_repository.count_filled_bars(symbol, start_date, end_date),
        )
