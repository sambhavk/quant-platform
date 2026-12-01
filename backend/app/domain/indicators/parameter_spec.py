"""One configurable input of an indicator or a learner (S-6.5).

The spec validates its own values, so the resolver stays a loop and a new kind
of bound is a change in one place. warmup_contribution is how
IndicatorService computes a warmup without knowing what any indicator does.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.exceptions.invalid_parameter_value_error import InvalidParameterValueError

ParameterKind = Literal["int", "float", "enum"]
WarmupContribution = Literal["window", "span", "none"]
ParameterValue = int | float | str

KIND_INT: ParameterKind = "int"
KIND_FLOAT: ParameterKind = "float"
KIND_ENUM: ParameterKind = "enum"
WARMUP_WINDOW: WarmupContribution = "window"
WARMUP_SPAN: WarmupContribution = "span"
WARMUP_NONE: WarmupContribution = "none"


@dataclass(frozen=True, slots=True)
class ParameterSpec:
    name: str
    label: str
    kind: ParameterKind
    default: ParameterValue
    description: str = ""
    minimum: int | float | None = None
    maximum: int | float | None = None
    allowed_values: tuple[str, ...] | None = None
    warmup_contribution: WarmupContribution = WARMUP_NONE

    def validate_value(self, value: ParameterValue) -> ParameterValue:
        """Returns the value in its declared type, or raises carrying the
        parameter name, the offending value and the one bound it violated, in
        the shape AC-tune-5 and AC-ind-3 assert on."""
        if self.kind == KIND_ENUM:
            return self._validate_enum(value)
        return self._validate_number(value)

    def _validate_enum(self, value: ParameterValue) -> str:
        allowed = self.allowed_values or ()
        if not isinstance(value, str) or value not in allowed:
            raise InvalidParameterValueError(
                details={"name": self.name, "value": value, "allowed_values": list(allowed)}
            )
        return value

    def _validate_number(self, value: ParameterValue) -> int | float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise InvalidParameterValueError(
                details={"name": self.name, "value": value, "kind": self.kind}
            )
        if self.kind == KIND_INT and not float(value).is_integer():
            raise InvalidParameterValueError(
                details={"name": self.name, "value": value, "kind": self.kind}
            )
        number: int | float = int(value) if self.kind == KIND_INT else float(value)
        if self.minimum is not None and number < self.minimum:
            raise InvalidParameterValueError(
                details={"name": self.name, "value": value, "minimum": self.minimum}
            )
        if self.maximum is not None and number > self.maximum:
            raise InvalidParameterValueError(
                details={"name": self.name, "value": value, "maximum": self.maximum}
            )
        return number
