"""The three periods of a strategy version as one value object (S-6.21).

Training and validation belong to the version, because they are what the model
was fitted and selected on. The test window belongs to the run: one artifact
is evaluated on many test windows over time, and pinning the test dates at
training time would also let the test set into model selection.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

from app.constants.market import PERIOD_TEST, PERIOD_TRAINING, PERIOD_VALIDATION


class PeriodSet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    training_start: date
    training_end: date
    validation_start: date
    validation_end: date
    test_start: date | None = None
    test_end: date | None = None

    def bounds(self, period: str) -> tuple[date, date] | None:
        """The one place a period name maps to its two dates, so no caller
        writes that mapping again."""
        pairs: dict[str, tuple[date | None, date | None]] = {
            PERIOD_TRAINING: (self.training_start, self.training_end),
            PERIOD_VALIDATION: (self.validation_start, self.validation_end),
            PERIOD_TEST: (self.test_start, self.test_end),
        }
        start, end = pairs[period]
        if start is None or end is None:
            return None
        return start, end

    @property
    def has_test_window(self) -> bool:
        return self.test_start is not None and self.test_end is not None
