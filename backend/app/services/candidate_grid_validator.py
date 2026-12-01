"""Refuse a candidate grid the search cannot run, before it is queued
(S-6.23, S-8.5).

A widened grid is the one search input a person types values into, so it is
the one that can be wrong: a name the method does not vary, an empty list, a
leaf size of zero, or a product of four value sets that would fit five hundred
models. All four are refused here, at the request, rather than in the worker
twenty minutes later - a search is queued as a job, so a refusal the worker
makes is a job the user has to go and read.

Per-value bounds are the learner's own `ParameterSpec`, not a second table:
the spec that refuses `leaf_size = 0` on a manual configuration refuses it in
a grid, and a family whose bounds change needs no edit here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.constants.search import MAXIMUM_CANDIDATE_COMBINATIONS
from app.domain.indicators.parameter_spec import ParameterSpec
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.search.candidate_grid import HyperparameterValue
from app.domain.search.hyperparameter_search import HyperparameterSearch
from app.domain.search.hyperparameter_search_registry import HyperparameterSearchRegistry
from app.exceptions.invalid_candidate_grid_error import InvalidCandidateGridError

REASON_VARIES_NOTHING = "the_method_varies_no_hyperparameter"
REASON_UNKNOWN_NAME = "the_method_does_not_vary_that_hyperparameter"
REASON_NO_VALUES = "a_hyperparameter_was_given_no_values"
REASON_TOO_MANY_COMBINATIONS = "the_grid_enumerates_more_candidates_than_the_bound"
REASON_NOT_A_NUMBER = "a_candidate_value_was_not_a_number"


class CandidateGridValidator:
    def __init__(
        self,
        search_registry: HyperparameterSearchRegistry,
        learner_registry: LearnerRegistry,
    ) -> None:
        self._search_registry = search_registry
        self._learner_registry = learner_registry

    def validate(
        self,
        learner_key: str,
        search_key: str | None,
        overrides: Mapping[str, Sequence[HyperparameterValue]],
    ) -> dict[str, list[HyperparameterValue]]:
        """The grid as the search will be bound to it: every value in its
        declared type, ascending, duplicates dropped.

        Sorted rather than taken as typed, because enumeration order is what a
        cancelled search leaves behind: a member that enumerates its cheapest
        axis first can only keep that promise if the values themselves ascend.
        """
        search = self._method(learner_key, search_key)
        grid = search.candidate_grid
        if not overrides:
            return grid.as_lists()
        if not grid.names:
            raise InvalidCandidateGridError(
                details={
                    "learner_key": learner_key,
                    "search_key": search.search_key,
                    "reason": REASON_VARIES_NOTHING,
                }
            )
        specs = {spec.name: spec for spec in self._learner_registry.get(learner_key).parameters}
        cleaned = {
            name: self._cleaned_values(name, values, specs[name])
            for name, values in self._known_names(overrides, grid.names, search.search_key).items()
        }
        widened = grid.merged_with(cleaned)
        self._assert_within_the_bound(widened.combination_count, search.search_key)
        return widened.as_lists()

    def _method(self, learner_key: str, search_key: str | None) -> HyperparameterSearch:
        if search_key is None:
            return self._search_registry.get(learner_key)
        return self._search_registry.get_by_search_key(learner_key, search_key)

    @staticmethod
    def _known_names(
        overrides: Mapping[str, Sequence[HyperparameterValue]],
        varied: tuple[str, ...],
        search_key: str,
    ) -> Mapping[str, Sequence[HyperparameterValue]]:
        unknown = sorted(name for name in overrides if name not in varied)
        if unknown:
            raise InvalidCandidateGridError(
                details={
                    "search_key": search_key,
                    "unknown_hyperparameters": unknown,
                    "varied_hyperparameters": list(varied),
                    "reason": REASON_UNKNOWN_NAME,
                }
            )
        return overrides

    @staticmethod
    def _cleaned_values(
        name: str, values: Sequence[HyperparameterValue], spec: ParameterSpec
    ) -> list[HyperparameterValue]:
        """Each value through the family's own spec, then deduplicated and
        ordered. The spec raises `ERR_PARAMETER_OUT_OF_RANGE` naming the value
        and the bound it broke, which is the same refusal a manual
        configuration gets for the same number."""
        if not values:
            raise InvalidCandidateGridError(
                details={"hyperparameter": name, "reason": REASON_NO_VALUES}
            )
        validated: set[HyperparameterValue] = set()
        for value in values:
            checked = spec.validate_value(value)
            if isinstance(checked, str):
                raise InvalidCandidateGridError(
                    details={"hyperparameter": name, "reason": REASON_NOT_A_NUMBER}
                )
            validated.add(checked)
        return sorted(validated)

    @staticmethod
    def _assert_within_the_bound(combination_count: int, search_key: str) -> None:
        if combination_count > MAXIMUM_CANDIDATE_COMBINATIONS:
            raise InvalidCandidateGridError(
                details={
                    "search_key": search_key,
                    "candidate_count": combination_count,
                    "maximum_candidate_combinations": MAXIMUM_CANDIDATE_COMBINATIONS,
                    "reason": REASON_TOO_MANY_COMBINATIONS,
                }
            )
