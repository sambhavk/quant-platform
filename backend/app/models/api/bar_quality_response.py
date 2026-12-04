"""How much of a run's window is real price history, as the API returns it."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.models.api.bar_quality import BarQuality


class BarQualityResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_count: int
    bar_count: int
    filled_bar_count: int
    real_bar_count: int

    @classmethod
    def from_quality(cls, quality: BarQuality) -> BarQualityResponse:
        return cls(
            session_count=quality.session_count,
            bar_count=quality.bar_count,
            filled_bar_count=quality.filled_bar_count,
            real_bar_count=quality.real_bar_count,
        )
