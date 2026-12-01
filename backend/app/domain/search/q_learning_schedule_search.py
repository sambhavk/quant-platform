"""QLearningScheduleSearch (S-6.23.3).

Specified rather than ported: ML4T tunes no Q-learning hyperparameters, so
every choice here is a design guess recorded as A-8 (S-25.5). Candidates run
cheapest first — every `dyna = 0` combination before any replay combination —
so a cancel or a timeout still leaves a usable table, and the member also
contributes the per-candidate training schedule the budget and patience
constants describe.
"""

from __future__ import annotations

from collections.abc import Iterator
from itertools import product

from app.constants.learners import LEARNER_KEY_Q_LEARNING
from app.constants.search import (
    Q_LEARNING_ALPHA_CANDIDATES,
    Q_LEARNING_CONVERGENCE_TOLERANCE,
    Q_LEARNING_DYNA_CANDIDATES,
    Q_LEARNING_EPOCH_BUDGET,
    Q_LEARNING_GAMMA_CANDIDATES,
    Q_LEARNING_MAX_TRIALS,
    Q_LEARNING_PATIENCE_EPOCHS,
    Q_LEARNING_RAR_DECAY_CANDIDATES,
    Q_LEARNING_REPEAT_COUNT,
    SEARCH_KEY_Q_LEARNING_SCHEDULE,
    SEARCH_LABEL_Q_LEARNING_SCHEDULE,
)
from app.domain.search.candidate_grid import CandidateGrid
from app.domain.search.grid_hyperparameter_search import GridHyperparameterSearch
from app.domain.search.hyperparameter_names import (
    HYPERPARAMETER_ALPHA,
    HYPERPARAMETER_DYNA,
    HYPERPARAMETER_GAMMA,
    HYPERPARAMETER_RANDOM_ACTION_DECAY_RATE,
)
from app.models.api.trial_result import TrialResult


class QLearningScheduleSearch(GridHyperparameterSearch):
    @staticmethod
    def default_candidate_grid() -> CandidateGrid:
        """`dyna` last, because it is the axis the enumeration below varies
        slowest: every replay-free combination is scored before any replay
        combination, whatever values the caller names."""
        return CandidateGrid(
            values={
                HYPERPARAMETER_ALPHA: Q_LEARNING_ALPHA_CANDIDATES,
                HYPERPARAMETER_GAMMA: Q_LEARNING_GAMMA_CANDIDATES,
                HYPERPARAMETER_RANDOM_ACTION_DECAY_RATE: Q_LEARNING_RAR_DECAY_CANDIDATES,
                HYPERPARAMETER_DYNA: Q_LEARNING_DYNA_CANDIDATES,
            }
        )

    @property
    def learner_key(self) -> str:
        return LEARNER_KEY_Q_LEARNING

    @property
    def search_key(self) -> str:
        return SEARCH_KEY_Q_LEARNING_SCHEDULE

    @property
    def label(self) -> str:
        return SEARCH_LABEL_Q_LEARNING_SCHEDULE

    @property
    def repeat_count(self) -> int:
        return Q_LEARNING_REPEAT_COUNT

    @property
    def epoch_budget(self) -> int:
        """The most epochs one candidate may train for."""
        return Q_LEARNING_EPOCH_BUDGET

    def enumerate_candidates(self) -> Iterator[dict[str, int | float]]:
        grid = self.candidate_grid
        for dyna, alpha, gamma, decay_rate in product(
            grid.values_for(HYPERPARAMETER_DYNA),
            grid.values_for(HYPERPARAMETER_ALPHA),
            grid.values_for(HYPERPARAMETER_GAMMA),
            grid.values_for(HYPERPARAMETER_RANDOM_ACTION_DECAY_RATE),
        ):
            yield {
                HYPERPARAMETER_ALPHA: alpha,
                HYPERPARAMETER_GAMMA: gamma,
                HYPERPARAMETER_RANDOM_ACTION_DECAY_RATE: decay_rate,
                HYPERPARAMETER_DYNA: dyna,
            }

    def should_stop_training(self, maximum_absolute_changes: tuple[float, ...]) -> bool:
        """Whether this candidate's training is finished, given the maximum
        absolute Q-table change observed in each epoch so far.

        Training stops when the epoch budget is spent, or early when the change
        per epoch has failed to shrink for `Q_LEARNING_PATIENCE_EPOCHS`
        consecutive epochs. The epoch count the caller reaches is what
        distinguishes a combination that converged from one that ran out of
        budget, which is why it is recorded on the trial rather than inferred.
        """
        if len(maximum_absolute_changes) >= self.epoch_budget:
            return True
        if len(maximum_absolute_changes) <= Q_LEARNING_PATIENCE_EPOCHS:
            return False
        recent = maximum_absolute_changes[-(Q_LEARNING_PATIENCE_EPOCHS + 1) :]
        return all(
            later >= earlier - Q_LEARNING_CONVERGENCE_TOLERANCE
            for earlier, later in zip(recent[:-1], recent[1:], strict=True)
        )

    def should_abandon(self, observed: tuple[TrialResult, ...]) -> bool:
        """Stop once the trial cap is reached, which bounds the product's growth
        if a candidate list is widened."""
        return len(observed) >= Q_LEARNING_MAX_TRIALS

    def recommend(self, trials: tuple[TrialResult, ...]) -> TrialResult:
        """The argmax of the mean, a tie broken toward `dyna = 0`: replay costs
        time and buys nothing when the scores are indistinguishable."""
        return min(
            self._trials_tied_at_best_mean(trials),
            key=lambda trial: trial.hyperparameters[HYPERPARAMETER_DYNA],
        )
