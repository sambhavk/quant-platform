"""Resolves a position sizer's own parameters (S-6.8, S-25.2 G-7).

One function, because two callers need the same answer and must not compute it
twice: `PeriodRunnerFactory` builds the sizer from it, and
`SimulationConfigFreezer` records what the sizer was built with. A second copy
would let the record disagree with the simulation the moment either side
changed.
"""

from __future__ import annotations

from typing import Any

from app.domain.simulation.position_sizer_definition import PositionSizerDefinition
from app.models.api.parameter_choice import ParameterChoice
from app.services.parameter_resolver import ParameterResolver


def resolve_sizer_parameters(
    definition: PositionSizerDefinition, choices: dict[str, ParameterChoice]
) -> dict[str, Any]:
    """Every value the sizer declares, resolved through the same resolver and
    the same declared bounds as every other parameter in the platform."""
    resolver = ParameterResolver(lambda _key: definition.parameters)
    return {
        name: parameter.value
        for name, parameter in resolver.resolve(definition.key, choices).items()
    }
