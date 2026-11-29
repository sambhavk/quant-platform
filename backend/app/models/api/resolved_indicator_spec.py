"""One indicator, fully resolved, as a strategy version stores it (S-6.5)."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.indicators.parameter_spec import ParameterValue


@dataclass(frozen=True, slots=True)
class ResolvedIndicatorSpec:
    indicator_key: str
    column_name: str
    resolved: dict[str, ParameterValue]
