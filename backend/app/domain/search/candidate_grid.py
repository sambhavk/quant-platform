"""The value sets a grid-driven search enumerates its candidates from
(S-6.23, S-25.2 G-5).

A search method used to read its candidate lists straight from the constants
module, which made the grid a property of the build rather than of the run.
The lists live here instead, as one immutable value object a method holds and a
caller may replace per run: the constants are still where the defaults are
written, and `merged_with` is the one place that decides what a partial
override means.

Declaration order is enumeration order, so the member that declares
`leaf_size` before `bags` keeps enumerating leaf sizes fastest whatever the
caller sends.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import prod

HyperparameterValue = int | float


@dataclass(frozen=True, slots=True)
class CandidateGrid:
    values: Mapping[str, tuple[HyperparameterValue, ...]]

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self.values)

    @property
    def combination_count(self) -> int:
        """How many candidates the full product holds, which is what the cost
        bound of A-5 is read against before a search is queued."""
        return prod(len(candidates) for candidates in self.values.values())

    def values_for(self, name: str) -> tuple[HyperparameterValue, ...]:
        return self.values[name]

    def merged_with(self, overrides: Mapping[str, Sequence[HyperparameterValue]]) -> CandidateGrid:
        """This grid with the named value sets replaced, the rest left alone.

        Keyed off this grid rather than off the overrides, so the result keeps
        the member's own declaration order and holds exactly the names the
        member searches: a name the member does not vary is refused by
        `CandidateGridValidator` before it reaches here, which is why nothing
        is dropped silently.
        """
        return CandidateGrid(
            values={
                name: tuple(overrides[name]) if name in overrides else candidates
                for name, candidates in self.values.items()
            }
        )

    def as_lists(self) -> dict[str, list[HyperparameterValue]]:
        """The grid as the catalog publishes it, so a screen can offer the
        defaults as editable values without naming a hyperparameter itself
        (R-18)."""
        return {name: list(candidates) for name, candidates in self.values.items()}
