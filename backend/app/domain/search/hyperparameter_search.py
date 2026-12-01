"""What a hyperparameter search method is (S-6.22, S-24.19).

Everything a family shares lives here: the standard-error band, the ranking and
the default recommendation. A member therefore contributes exactly three
things — its enumeration, its stopping rule and its recommendation rule — and
restates no bookkeeping. The band rule itself is the `find_indistinguishable_region`
tolerance of the user's `assess_learners` work, scaled to the measurement noise
rather than to a fixed percentage (S-25.5).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace

from app.constants.search import STANDARD_ERROR_MULTIPLE
from app.domain.search.candidate_grid import CandidateGrid, HyperparameterValue
from app.models.api.trial_result import TrialResult

FIRST_RANK = 1


class HyperparameterSearch(ABC):
    @property
    @abstractmethod
    def learner_key(self) -> str: ...

    @property
    @abstractmethod
    def search_key(self) -> str: ...

    @property
    @abstractmethod
    def repeat_count(self) -> int: ...

    @abstractmethod
    def enumerate_candidates(self) -> Iterator[dict[str, int | float]]: ...

    @property
    def candidate_grid(self) -> CandidateGrid:
        """The value sets this method varies, which is what the catalog
        publishes and what a caller may replace. A method that varies nothing
        declares nothing, which is how "no grid to edit" reaches the screen as
        a fact about the method rather than as a key written into it (R-18).
        """
        return CandidateGrid(values={})

    def bind_candidate_grid(
        self,
        overrides: Mapping[str, Sequence[HyperparameterValue]],  # noqa: ARG002
    ) -> HyperparameterSearch:
        """The method the caller should search with for these value sets.

        A method with nothing to vary returns itself, so the service binds the
        grid unconditionally and never asks whether the method it is holding
        has one (S-6.23.4).
        """
        return self

    def bind_resolved_hyperparameters(
        self,
        hyperparameters: dict[str, int | float],  # noqa: ARG002
    ) -> HyperparameterSearch:
        """The method the caller should search with for this version.

        A searching member ignores the version's resolved values and returns
        itself; `NoSearchRequired` returns a copy bound to them, which is how
        the Null Object yields the version's own single candidate without the
        caller testing which family it is holding (S-6.23.4).
        """
        return self

    def should_abandon(self, observed: tuple[TrialResult, ...]) -> bool:  # noqa: ARG002
        return False

    def recommend(self, trials: tuple[TrialResult, ...]) -> TrialResult:
        """The trial the platform puts forward; by default the highest mean.

        The caller has already established that at least one trial scored: a
        run where none did raises before a recommendation is asked for
        (S-6.22.9).
        """
        return self.rank_trials(trials)[0]

    def rank_trials(self, trials: tuple[TrialResult, ...]) -> tuple[TrialResult, ...]:
        """Resolve `rank` and `is_within_band` over a run's trials.

        Scored trials come first, ordered by mean descending with rank 1 as the
        highest, ties keeping enumeration order. Unscored trials follow with a
        null rank and outside the band, because a candidate whose every repeat
        raised is recorded rather than dropped.
        """
        measured = self._measured_by_mean_descending(trials)
        if not measured:
            return trials
        best_mean, best_standard_error, _ = measured[0]
        threshold = best_mean - STANDARD_ERROR_MULTIPLE * best_standard_error
        ranked = tuple(
            replace(trial, rank=position + FIRST_RANK, is_within_band=mean >= threshold)
            for position, (mean, _, trial) in enumerate(measured)
        )
        unscored = tuple(trial for trial in trials if trial.objective_mean is None)
        return ranked + unscored

    def _trials_within_band(self, trials: tuple[TrialResult, ...]) -> tuple[TrialResult, ...]:
        """The band members, highest mean first: the scores a member may treat
        as indistinguishable from the best."""
        return tuple(trial for trial in self.rank_trials(trials) if trial.is_within_band)

    def _trials_tied_at_best_mean(self, trials: tuple[TrialResult, ...]) -> tuple[TrialResult, ...]:
        """The band members whose mean equals the highest mean.

        This is what a member breaks a tie over when it keeps the default
        argmax: the rule picks among genuinely equal scores and never moves the
        recommendation off the top-ranked mean.
        """
        banded = self._trials_within_band(trials)
        if not banded:
            return banded
        best_mean = banded[0].objective_mean
        return tuple(trial for trial in banded if trial.objective_mean == best_mean)

    @staticmethod
    def _measured_by_mean_descending(
        trials: tuple[TrialResult, ...],
    ) -> list[tuple[float, float, TrialResult]]:
        measured: list[tuple[float, float, TrialResult]] = []
        for trial in trials:
            if trial.objective_mean is None or trial.objective_standard_error is None:
                continue
            measured.append((trial.objective_mean, trial.objective_standard_error, trial))
        measured.sort(key=lambda entry: entry[0], reverse=True)
        return measured
