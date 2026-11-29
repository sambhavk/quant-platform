"""The stored configuration of an ML strategy (S-6.10)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.constants.labeling import (
    LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE,
    MAXIMUM_BIN_COUNT,
    MINIMUM_BIN_COUNT,
)
from app.constants.learners import (
    DEFAULT_DISCRETIZER_BIN_COUNT,
    DEFAULT_MINIMUM_HOLDING_DAYS,
)
from app.constants.strategies import MINIMUM_CONFIDENCE_DEFAULT
from app.models.api.indicator_spec_config import IndicatorSpecConfig
from app.models.api.parameter_choice import ParameterChoice

MINIMUM_HOLDING_DAYS_FLOOR = 1
CONFIDENCE_FLOOR = 0.0
CONFIDENCE_CEILING = 1.0


class LabelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    label_builder_key: str = LABEL_BUILDER_KEY_FORWARD_RETURN_QUANTILE
    parameter_choices: dict[str, ParameterChoice] = Field(default_factory=dict)


class DiscretizationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    bin_count: int = Field(
        default=DEFAULT_DISCRETIZER_BIN_COUNT, ge=MINIMUM_BIN_COUNT, le=MAXIMUM_BIN_COUNT
    )


class MLStrategyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    indicators: tuple[IndicatorSpecConfig, ...]
    learner_key: str = Field(min_length=1)
    learner_parameter_choices: dict[str, ParameterChoice] = Field(default_factory=dict)
    label: LabelConfig = Field(default_factory=LabelConfig)
    discretization: DiscretizationConfig | None = None
    minimum_confidence: float = Field(
        default=MINIMUM_CONFIDENCE_DEFAULT, ge=CONFIDENCE_FLOOR, le=CONFIDENCE_CEILING
    )
    minimum_holding_days: int = Field(
        default=DEFAULT_MINIMUM_HOLDING_DAYS, ge=MINIMUM_HOLDING_DAYS_FLOOR
    )
    allow_short: bool = False

    @property
    def feature_columns(self) -> tuple[str, ...]:
        return tuple(spec.column_name for spec in self.indicators)
