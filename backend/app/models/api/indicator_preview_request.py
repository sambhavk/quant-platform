"""What POST /api/catalog/indicators/preview accepts (S-8.3, S-25.2 G-1).

The request names stored indicator configurations by id rather than carrying
parameter choices, so a preview and a saved strategy draw the same layer from
the same row and a plot can never show a window the registry does not hold.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

MINIMUM_CONFIG_COUNT = 1
REPEATED_CONFIGURATION_MESSAGE = "an indicator configuration may appear once"


class IndicatorPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1)
    start_date: date
    end_date: date
    indicator_config_ids: list[int] = Field(min_length=MINIMUM_CONFIG_COUNT)

    @field_validator("indicator_config_ids")
    @classmethod
    def reject_repeated_configuration(cls, config_ids: list[int]) -> list[int]:
        """The same configuration named twice would compute one column twice
        and draw one layer on top of itself."""
        if len(set(config_ids)) != len(config_ids):
            raise ValueError(REPEATED_CONFIGURATION_MESSAGE)
        return config_ids
