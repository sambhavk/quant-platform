"""LeafSizeBagCountGridSearch (S-6.23.2).

The nested enumeration and the per-cell repeat-and-average of the user's
`grid_search_leaf_size_and_bags.py`, with the candidate lists and the
repeat count moved into constants and the score changed to the validation
strategy metric (A-9, S-25.5). `leaf_size` varies fastest, so a cancelled run
leaves a contiguous block of completed cells rather than a scatter.
"""

from __future__ import annotations

from collections.abc import Iterator

from app.constants.learners import LEARNER_KEY_RANDOM_FOREST
from app.constants.search import (
    RANDOM_FOREST_BAG_COUNT_CANDIDATES,
    RANDOM_FOREST_LEAF_SIZE_CANDIDATES,
    RANDOM_FOREST_REPEAT_COUNT,
    SEARCH_KEY_LEAF_SIZE_BAG_COUNT_GRID,
    SEARCH_LABEL_LEAF_SIZE_BAG_COUNT_GRID,
)
from app.domain.search.candidate_grid import CandidateGrid
from app.domain.search.grid_hyperparameter_search import GridHyperparameterSearch
from app.domain.search.hyperparameter_names import (
    HYPERPARAMETER_BAGS,
    HYPERPARAMETER_LEAF_SIZE,
)
from app.models.api.trial_result import TrialResult


class LeafSizeBagCountGridSearch(GridHyperparameterSearch):
    @staticmethod
    def default_candidate_grid() -> CandidateGrid:
        """`leaf_size` first, which is both the order the trial table reads in
        and the axis that varies fastest below."""
        return CandidateGrid(
            values={
                HYPERPARAMETER_LEAF_SIZE: RANDOM_FOREST_LEAF_SIZE_CANDIDATES,
                HYPERPARAMETER_BAGS: RANDOM_FOREST_BAG_COUNT_CANDIDATES,
            }
        )

    @property
    def learner_key(self) -> str:
        return LEARNER_KEY_RANDOM_FOREST

    @property
    def search_key(self) -> str:
        return SEARCH_KEY_LEAF_SIZE_BAG_COUNT_GRID

    @property
    def label(self) -> str:
        return SEARCH_LABEL_LEAF_SIZE_BAG_COUNT_GRID

    @property
    def repeat_count(self) -> int:
        return RANDOM_FOREST_REPEAT_COUNT

    def enumerate_candidates(self) -> Iterator[dict[str, int | float]]:
        for bags in self.candidate_grid.values_for(HYPERPARAMETER_BAGS):
            for leaf_size in self.candidate_grid.values_for(HYPERPARAMETER_LEAF_SIZE):
                yield {HYPERPARAMETER_LEAF_SIZE: leaf_size, HYPERPARAMETER_BAGS: bags}

    def recommend(self, trials: tuple[TrialResult, ...]) -> TrialResult:
        """The argmax of the mean, a tie broken toward fewer bags and then
        larger leaves: the cheaper model when the scores cannot be told
        apart."""
        return min(
            self._trials_tied_at_best_mean(trials),
            key=lambda trial: (
                trial.hyperparameters[HYPERPARAMETER_BAGS],
                -trial.hyperparameters[HYPERPARAMETER_LEAF_SIZE],
            ),
        )
