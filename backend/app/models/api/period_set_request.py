"""What POST /api/market-data/periods accepts (S-25.2 G-4).

Two ways to name the same split, because the Periods tab offers both. A preset
key turns the window's sessions into three periods by fraction. Custom dates
name the two interior cut points and nothing else: the outer bounds are the
window, and each later period starts the purge gap after the previous one
ends, so those four dates are never the caller's to choose.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.constants.periods import DEFAULT_SPLIT_KEY, SPLIT_KEY_CUSTOM, SPLIT_KEYS
from app.domain.market.timeframe import Timeframe

UNKNOWN_SPLIT_MESSAGE = f"split_key must be one of {', '.join(SPLIT_KEYS)}."
CUSTOM_NEEDS_BOTH_CUTS_MESSAGE = (
    "A custom split needs both training_end and validation_end, and a preset takes neither."
)


class PeriodSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    symbol: str = Field(min_length=1)
    timeframe: Timeframe
    start_date: date
    end_date: date
    split_key: str = DEFAULT_SPLIT_KEY
    exchange_key: str | None = None
    training_end: date | None = None
    validation_end: date | None = None

    @model_validator(mode="after")
    def reject_mismatched_split(self) -> PeriodSetRequest:
        """The cut points and the preset key have to agree, or the response
        would report a split it did not draw."""
        if self.split_key not in SPLIT_KEYS:
            raise ValueError(UNKNOWN_SPLIT_MESSAGE)
        if (self.training_end is None) != (self.validation_end is None):
            raise ValueError(CUSTOM_NEEDS_BOTH_CUTS_MESSAGE)
        is_custom = self.split_key == SPLIT_KEY_CUSTOM
        if (self.training_end is not None) != is_custom:
            raise ValueError(CUSTOM_NEEDS_BOTH_CUTS_MESSAGE)
        return self
