"""Turn each declared parameter into one concrete, validated value and record
where it came from (S-6.8).

The resolver imports no registry: `registry_lookup` is a callable supplied by
build_dependencies, backed by IndicatorRegistry or LearnerRegistry, so a third
parameterized entity needs no change here.
"""

from __future__ import annotations

from collections.abc import Callable

from app.domain.indicators.parameter_spec import ParameterSpec
from app.exceptions.unknown_parameter_error import UnknownParameterError
from app.models.api.parameter_choice import ParameterChoice
from app.models.api.resolved_parameter import (
    PROVENANCE_DEFAULT,
    PROVENANCE_MANUAL,
    ResolvedParameter,
)

RegistryLookup = Callable[[str], tuple[ParameterSpec, ...]]


class ParameterResolver:
    def __init__(self, registry_lookup: RegistryLookup) -> None:
        self._registry_lookup = registry_lookup

    def resolve(
        self, owner_key: str, choices: dict[str, ParameterChoice]
    ) -> dict[str, ResolvedParameter]:
        """The result holds exactly one entry per declared parameter, so a
        stored resolved_parameters document is complete and changing a catalog
        default later cannot alter the meaning of a version saved earlier
        (R-9)."""
        specs = self._registry_lookup(owner_key)
        self._reject_undeclared(owner_key, specs, choices)
        resolved: dict[str, ResolvedParameter] = {}
        for spec in specs:
            choice = choices.get(spec.name)
            if choice is None:
                resolved[spec.name] = ResolvedParameter(
                    name=spec.name, value=spec.default, provenance=PROVENANCE_DEFAULT
                )
                continue
            resolved[spec.name] = ResolvedParameter(
                name=spec.name,
                value=spec.validate_value(choice.value),
                provenance=PROVENANCE_MANUAL,
            )
        return resolved

    @staticmethod
    def _reject_undeclared(
        owner_key: str,
        specs: tuple[ParameterSpec, ...],
        choices: dict[str, ParameterChoice],
    ) -> None:
        """A stale frontend or a hand-written body must not silently
        contribute a value nobody reads."""
        declared = {spec.name for spec in specs}
        undeclared = sorted(set(choices) - declared)
        if undeclared:
            raise UnknownParameterError(
                details={
                    "name": undeclared[0],
                    "owner_key": owner_key,
                    "unknown_parameters": undeclared,
                    "declared_parameters": sorted(declared),
                }
            )
