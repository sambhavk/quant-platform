"""NoSearchRequired (S-6.23.4), the Null Object of the search family (S-5).

Linear regression has nothing worth searching, so instead of a branch in
`HyperparameterSearchService` and in the job handler asking whether this family
has hyperparameters, the family registers a method that yields the version's
resolved values unchanged. The Train action then behaves identically for all
four families, and a fifth family that needs no search registers this instead
of being special-cased (S-24.19).
"""

from __future__ import annotations

from collections.abc import Iterator

from app.constants.learners import LEARNER_KEY_LINEAR_REGRESSION
from app.constants.search import SEARCH_KEY_NONE, SEARCH_LABEL_NONE
from app.domain.search.hyperparameter_search import HyperparameterSearch
from app.models.api.trial_result import TrialResult

SINGLE_FIT_REPEAT_COUNT = 1
ONLY_TRIAL_INDEX = 0


class NoSearchRequired(HyperparameterSearch):
    def __init__(
        self,
        hyperparameters: dict[str, int | float] | None = None,
        learner_key: str = LEARNER_KEY_LINEAR_REGRESSION,
    ) -> None:
        self._hyperparameters: dict[str, int | float] = dict(hyperparameters or {})
        self._learner_key = learner_key

    @property
    def learner_key(self) -> str:
        """Which family this instance stands in for. Linear regression's only
        method, and every other family's opt-out: "None - use the learner
        values" on the Search tab is this member registered as an alternative
        for that family, not a branch in the service (S-25.2 G-5).
        """
        return self._learner_key

    @property
    def search_key(self) -> str:
        return SEARCH_KEY_NONE

    @property
    def label(self) -> str:
        return SEARCH_LABEL_NONE

    @property
    def repeat_count(self) -> int:
        return SINGLE_FIT_REPEAT_COUNT

    def bind_resolved_hyperparameters(
        self, hyperparameters: dict[str, int | float]
    ) -> HyperparameterSearch:
        return NoSearchRequired(hyperparameters, self._learner_key)

    def enumerate_candidates(self) -> Iterator[dict[str, int | float]]:
        yield dict(self._hyperparameters)

    def recommend(self, trials: tuple[TrialResult, ...]) -> TrialResult:
        return trials[ONLY_TRIAL_INDEX]
