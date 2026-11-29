"""Turn a strategy config's indicator list plus the version's stored resolved
parameters into the ResolvedIndicatorSpec tuple the indicator service needs
(S-6.5, S-6.9).

One function, used by every caller that has to rebuild the feature frame - the
orchestrator, the training data builder and the search - so the pairing of a
config entry with its stored values is written once. The values come from the
version's resolved_parameters, never from a catalog default read at run time:
that is what makes a saved version reproducible after a default changes (R-9).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.models.api.indicator_spec_config import IndicatorSpecConfig
from app.models.api.resolved_indicator_spec import ResolvedIndicatorSpec

VALUE_FIELD = "value"


def assemble_indicator_specs(
    indicators: Sequence[IndicatorSpecConfig],
    resolved_parameters: dict[str, Any],
) -> tuple[ResolvedIndicatorSpec, ...]:
    return tuple(
        ResolvedIndicatorSpec(
            indicator_key=indicator.indicator_key,
            column_name=indicator.column_name,
            resolved=_values_for(resolved_parameters, indicator.indicator_key),
        )
        for indicator in indicators
    )


def _values_for(resolved_parameters: dict[str, Any], owner_key: str) -> dict[str, Any]:
    """A resolved_parameters document holds one ResolvedParameter per declared
    parameter; the indicator function wants name to value."""
    owner = resolved_parameters.get(owner_key, {})
    return {
        name: entry[VALUE_FIELD] if isinstance(entry, dict) else entry
        for name, entry in owner.items()
    }
