"""A search method whose candidates are the product of declared value sets
(S-6.23, S-25.2 G-5).

Three of the four registered methods are grids over a fixed set of names, and
all three answer the same two questions the same way: what do I vary by
default, and what do I become when the caller names different values? Those
answers live here once, so a member still contributes only its enumeration
order, its stopping rule and its recommendation.

`NoSearchRequired` is deliberately not one of these: it varies nothing, and the
base class's no-op binding is what makes "search this family with the values it
already holds" need no branch in the service.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence

from app.domain.search.candidate_grid import CandidateGrid, HyperparameterValue
from app.domain.search.hyperparameter_search import HyperparameterSearch


class GridHyperparameterSearch(HyperparameterSearch, ABC):
    def __init__(self, candidate_grid: CandidateGrid | None = None) -> None:
        self._candidate_grid = candidate_grid or self.default_candidate_grid()

    @staticmethod
    @abstractmethod
    def default_candidate_grid() -> CandidateGrid:
        """The value sets this method searches when the caller names none: the
        constants of S-11.8, which stay the one written record of them."""

    @property
    def candidate_grid(self) -> CandidateGrid:
        return self._candidate_grid

    def bind_candidate_grid(
        self, overrides: Mapping[str, Sequence[HyperparameterValue]]
    ) -> HyperparameterSearch:
        """A copy of this method searching the caller's value sets.

        A copy rather than a mutation, because the instance this is asked of is
        the one the registry holds: a run that widened the grid must not widen
        it for the next run, which is the same reason
        `bind_resolved_hyperparameters` copies.
        """
        return type(self)(self._candidate_grid.merged_with(overrides))
