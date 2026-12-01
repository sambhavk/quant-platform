"""LeafSizeSweepSearch (S-6.23.1).

The one-dimensional sweep of the user's `assess_learners` work, with the
objective changed from RMSE to the validation strategy metric (A-9, S-25.5).
Its recommendation is that work's `find_indistinguishable_region` rule: the
curve is flat near its optimum, so the argmax alone is sampling noise, and of
two leaf sizes that cannot be told apart the deeper tree is the more
overfitted. The argmax is still the top-ranked row of the trial table, so the
user sees both and confirms one (R-21).
"""

from __future__ import annotations

from collections.abc import Iterator

from app.constants.learners import LEARNER_KEY_DECISION_TREE
from app.constants.search import (
    DECISION_TREE_LEAF_SIZE_CANDIDATES,
    DECISION_TREE_REPEAT_COUNT,
    SEARCH_KEY_LEAF_SIZE_SWEEP,
    SEARCH_LABEL_LEAF_SIZE_SWEEP,
)
from app.domain.search.candidate_grid import CandidateGrid
from app.domain.search.grid_hyperparameter_search import GridHyperparameterSearch
from app.domain.search.hyperparameter_names import HYPERPARAMETER_LEAF_SIZE
from app.models.api.trial_result import TrialResult


class LeafSizeSweepSearch(GridHyperparameterSearch):
    @staticmethod
    def default_candidate_grid() -> CandidateGrid:
        return CandidateGrid(values={HYPERPARAMETER_LEAF_SIZE: DECISION_TREE_LEAF_SIZE_CANDIDATES})

    @property
    def learner_key(self) -> str:
        return LEARNER_KEY_DECISION_TREE

    @property
    def search_key(self) -> str:
        return SEARCH_KEY_LEAF_SIZE_SWEEP

    @property
    def label(self) -> str:
        return SEARCH_LABEL_LEAF_SIZE_SWEEP

    @property
    def repeat_count(self) -> int:
        return DECISION_TREE_REPEAT_COUNT

    def enumerate_candidates(self) -> Iterator[dict[str, int | float]]:
        for leaf_size in self.candidate_grid.values_for(HYPERPARAMETER_LEAF_SIZE):
            yield {HYPERPARAMETER_LEAF_SIZE: leaf_size}

    def recommend(self, trials: tuple[TrialResult, ...]) -> TrialResult:
        return max(
            self._trials_within_band(trials),
            key=lambda trial: trial.hyperparameters[HYPERPARAMETER_LEAF_SIZE],
        )
