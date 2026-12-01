"""One declared parameter of an indicator, with the configured value beside
its bounds (S-25.2 G-1).

The indicator detail screen prints the sentence, the bounds and the current
value on one row, so they travel together rather than as a catalog entry the
client has to join against a configuration.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.domain.indicators.parameter_spec import ParameterSpec, ParameterValue


class IndicatorParameterResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    label: str
    kind: str
    description: str
    default: ParameterValue
    value: ParameterValue
    warmup_contribution: str
    minimum: int | float | None = None
    maximum: int | float | None = None
    allowed_values: list[str] | None = None

    @classmethod
    def from_spec(cls, spec: ParameterSpec, value: ParameterValue) -> IndicatorParameterResponse:
        return cls(
            name=spec.name,
            label=spec.label,
            kind=spec.kind,
            description=spec.description,
            default=spec.default,
            value=value,
            warmup_contribution=spec.warmup_contribution,
            minimum=spec.minimum,
            maximum=spec.maximum,
            allowed_values=list(spec.allowed_values) if spec.allowed_values else None,
        )
