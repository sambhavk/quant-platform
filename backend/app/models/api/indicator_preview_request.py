"""What POST /api/catalog/indicators/preview accepts (S-8.3).

The specs are the same configuration objects a strategy stores, so a preview
and a saved strategy resolve their parameters through one code path.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.models.api.indicator_spec_config import IndicatorSpecConfig

MINIMUM_SPEC_COUNT = 1


class IndicatorPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)
    start_date: date
    end_date: date
    specs: list[IndicatorSpecConfig] = Field(min_length=MINIMUM_SPEC_COUNT)
