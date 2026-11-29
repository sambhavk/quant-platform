"""Unit tests for the hyperparameter search family (S-6.22, S-6.23).

Covers the band and ranking bookkeeping the abstraction owns and the three
pieces each member contributes. Trials are built directly, so the band,
ranking and recommendation assertions depend on the aggregation under test
rather than on a fit, a backtest or market data.
"""

from __future__ import annotations

from collections.abc import Iterator
from itertools import product

import pytest

from app.constants.errors import ERR_UNKNOWN_SEARCH_METHOD
from app.constants.learners import (
    LEARNER_KEY_DECISION_TREE,
    LEARNER_KEY_LINEAR_REGRESSION,
    LEARNER_KEY_Q_LEARNING,
    LEARNER_KEY_RANDOM_FOREST,
    LEARNER_KEYS,
)
from app.constants.search import (
    DECISION_TREE_LEAF_SIZE_CANDIDATES,
    DECISION_TREE_REPEAT_COUNT,
    Q_LEARNING_ALPHA_CANDIDATES,
    Q_LEARNING_DYNA_CANDIDATES,
    Q_LEARNING_EPOCH_BUDGET,
    Q_LEARNING_GAMMA_CANDIDATES,
    Q_LEARNING_MAX_TRIALS,
    Q_LEARNING_PATIENCE_EPOCHS,
    Q_LEARNING_RAR_DECAY_CANDIDATES,
    Q_LEARNING_REPEAT_COUNT,
    RANDOM_FOREST_BAG_COUNT_CANDIDATES,
    RANDOM_FOREST_LEAF_SIZE_CANDIDATES,
    RANDOM_FOREST_REPEAT_COUNT,
    SEARCH_KEY_LEAF_SIZE_BAG_COUNT_GRID,
    SEARCH_KEY_LEAF_SIZE_SWEEP,
    SEARCH_KEY_NONE,
    SEARCH_KEY_Q_LEARNING_SCHEDULE,
    STANDARD_ERROR_MULTIPLE,
)
from app.domain.learners.builtin_learners import register_builtin_learners
from app.domain.learners.learner_registry import LearnerRegistry
from app.domain.search.builtin_searches import register_builtin_searches
from app.domain.search.hyperparameter_names import (
    HYPERPARAMETER_ALPHA,
    HYPERPARAMETER_BAGS,
    HYPERPARAMETER_DYNA,
    HYPERPARAMETER_GAMMA,
    HYPERPARAMETER_LEAF_SIZE,
    HYPERPARAMETER_RANDOM_ACTION_DECAY_RATE,
)
from app.domain.search.hyperparameter_search import HyperparameterSearch
from app.domain.search.hyperparameter_search_registry import HyperparameterSearchRegistry
from app.domain.search.leaf_size_bag_count_grid_search import LeafSizeBagCountGridSearch
from app.domain.search.leaf_size_sweep_search import LeafSizeSweepSearch
from app.domain.search.no_search_required import SINGLE_FIT_REPEAT_COUNT, NoSearchRequired
from app.domain.search.q_learning_schedule_search import QLearningScheduleSearch
from app.exceptions.unknown_search_method_error import UnknownSearchMethodError
from app.models.api.trial_result import TrialResult

UNREGISTERED_LEARNER_KEY = "gradient_boosting"
OBJECTIVE_SPREAD = 0.001


def build_trial(
    hyperparameters: dict[str, int | float],
    objective_mean: float | None,
    objective_standard_error: float | None = 0.0,
) -> TrialResult:
    values = () if objective_mean is None else (objective_mean,)
    return TrialResult(
        hyperparameters=hyperparameters,
        objective_values=values,
        objective_mean=objective_mean,
        objective_standard_error=None if objective_mean is None else objective_standard_error,
    )


def build_leaf_trial(
    leaf_size: int, objective_mean: float | None, standard_error: float = 0.0
) -> TrialResult:
    return build_trial({HYPERPARAMETER_LEAF_SIZE: leaf_size}, objective_mean, standard_error)


def build_grid_trial(leaf_size: int, bags: int, objective_mean: float) -> TrialResult:
    return build_trial(
        {HYPERPARAMETER_LEAF_SIZE: leaf_size, HYPERPARAMETER_BAGS: bags}, objective_mean
    )


def build_q_learning_trial(dyna: int, objective_mean: float) -> TrialResult:
    return build_trial({HYPERPARAMETER_DYNA: dyna}, objective_mean)


class StubSearch(HyperparameterSearch):
    """A member that contributes nothing of its own, so the inherited
    bookkeeping is what the assertions see."""

    @property
    def learner_key(self) -> str:
        return UNREGISTERED_LEARNER_KEY

    @property
    def search_key(self) -> str:
        return SEARCH_KEY_NONE

    @property
    def repeat_count(self) -> int:
        return DECISION_TREE_REPEAT_COUNT

    def enumerate_candidates(self) -> Iterator[dict[str, int | float]]:
        yield {HYPERPARAMETER_LEAF_SIZE: DECISION_TREE_LEAF_SIZE_CANDIDATES[0]}


@pytest.fixture
def populated_registry() -> HyperparameterSearchRegistry:
    registry = HyperparameterSearchRegistry()
    register_builtin_searches(registry)
    return registry


@pytest.fixture
def learner_registry() -> LearnerRegistry:
    registry = LearnerRegistry()
    register_builtin_learners(registry)
    return registry


def test_every_family_resolves_to_its_own_method(
    populated_registry: HyperparameterSearchRegistry,
) -> None:
    resolved = {key: populated_registry.get(key).search_key for key in LEARNER_KEYS}
    assert resolved == {
        LEARNER_KEY_LINEAR_REGRESSION: SEARCH_KEY_NONE,
        LEARNER_KEY_DECISION_TREE: SEARCH_KEY_LEAF_SIZE_SWEEP,
        LEARNER_KEY_RANDOM_FOREST: SEARCH_KEY_LEAF_SIZE_BAG_COUNT_GRID,
        LEARNER_KEY_Q_LEARNING: SEARCH_KEY_Q_LEARNING_SCHEDULE,
    }


def test_registered_keys_cover_exactly_the_four_families(
    populated_registry: HyperparameterSearchRegistry,
) -> None:
    assert {search.learner_key for search in populated_registry.all()} == set(LEARNER_KEYS)


def test_unknown_learner_key_raises_with_the_key_in_the_details(
    populated_registry: HyperparameterSearchRegistry,
) -> None:
    with pytest.raises(UnknownSearchMethodError) as raised:
        populated_registry.get(UNREGISTERED_LEARNER_KEY)
    assert raised.value.error_code == ERR_UNKNOWN_SEARCH_METHOD
    assert raised.value.details == {"learner_key": UNREGISTERED_LEARNER_KEY}


def test_registering_a_second_method_for_a_family_replaces_the_first(
    populated_registry: HyperparameterSearchRegistry,
) -> None:
    populated_registry.register(LeafSizeSweepSearch())
    assert len(populated_registry.all()) == len(LEARNER_KEYS)


def test_every_member_asks_for_at_least_one_fit(
    populated_registry: HyperparameterSearchRegistry,
) -> None:
    assert all(search.repeat_count >= 1 for search in populated_registry.all())


def test_every_member_searches_only_names_its_family_declares(
    populated_registry: HyperparameterSearchRegistry,
    learner_registry: LearnerRegistry,
) -> None:
    for search in populated_registry.all():
        declared = {spec.name for spec in learner_registry.get(search.learner_key).parameters}
        searched = {name for candidate in search.enumerate_candidates() for name in candidate}
        assert searched <= declared


def test_a_searching_member_binds_to_itself() -> None:
    sweep = LeafSizeSweepSearch()
    assert sweep.bind_resolved_hyperparameters({HYPERPARAMETER_LEAF_SIZE: 5}) is sweep


def test_ranks_run_from_one_without_gaps_in_descending_mean_order() -> None:
    trials = tuple(
        build_leaf_trial(leaf_size, objective_mean)
        for leaf_size, objective_mean in ((1, 0.2), (5, 0.9), (10, 0.5))
    )
    ranked = StubSearch().rank_trials(trials)
    assert [trial.rank for trial in ranked] == [1, 2, 3]
    assert [trial.hyperparameters[HYPERPARAMETER_LEAF_SIZE] for trial in ranked] == [5, 10, 1]


def test_equal_means_keep_enumeration_order() -> None:
    trials = tuple(build_leaf_trial(leaf_size, 0.5) for leaf_size in (10, 1, 5))
    ranked = StubSearch().rank_trials(trials)
    assert [trial.hyperparameters[HYPERPARAMETER_LEAF_SIZE] for trial in ranked] == [10, 1, 5]


def test_a_mean_exactly_at_the_threshold_is_within_the_band() -> None:
    best_mean = 1.0
    best_standard_error = 0.1
    threshold = best_mean - STANDARD_ERROR_MULTIPLE * best_standard_error
    trials = (
        build_leaf_trial(1, best_mean, best_standard_error),
        build_leaf_trial(5, threshold),
        build_leaf_trial(10, threshold - OBJECTIVE_SPREAD),
    )
    ranked = StubSearch().rank_trials(trials)
    assert [trial.is_within_band for trial in ranked] == [True, True, False]


def test_an_unscored_candidate_is_kept_but_excluded_from_ranking() -> None:
    trials = (
        build_leaf_trial(1, 0.4),
        build_leaf_trial(5, None),
        build_leaf_trial(10, 0.8),
    )
    ranked = StubSearch().rank_trials(trials)
    unscored = ranked[-1]
    assert len(ranked) == len(trials)
    assert unscored.hyperparameters[HYPERPARAMETER_LEAF_SIZE] == 5
    assert unscored.rank is None
    assert unscored.objective_mean is None
    assert unscored.is_within_band is False
    assert [trial.rank for trial in ranked[:-1]] == [1, 2]


def test_a_run_where_no_candidate_scored_produces_no_ranks() -> None:
    trials = tuple(build_leaf_trial(leaf_size, None) for leaf_size in (1, 5))
    ranked = StubSearch().rank_trials(trials)
    assert all(trial.rank is None for trial in ranked)
    assert not any(trial.is_within_band for trial in ranked)


def test_the_default_recommendation_is_the_highest_mean() -> None:
    trials = (
        build_leaf_trial(1, 0.4),
        build_leaf_trial(5, 0.9),
        build_leaf_trial(10, 0.8),
    )
    recommended = StubSearch().recommend(trials)
    assert recommended.hyperparameters[HYPERPARAMETER_LEAF_SIZE] == 5
    assert recommended.rank == 1


def test_the_default_stopping_rule_never_abandons() -> None:
    trials = (build_leaf_trial(1, 0.4),)
    assert StubSearch().should_abandon(trials) is False


def test_the_sweep_identifies_itself_to_the_registry() -> None:
    sweep = LeafSizeSweepSearch()
    assert sweep.learner_key == LEARNER_KEY_DECISION_TREE
    assert sweep.search_key == SEARCH_KEY_LEAF_SIZE_SWEEP
    assert sweep.repeat_count == DECISION_TREE_REPEAT_COUNT


def test_enumerates_every_leaf_size_candidate_ascending() -> None:
    candidates = list(LeafSizeSweepSearch().enumerate_candidates())
    assert len(candidates) == len(DECISION_TREE_LEAF_SIZE_CANDIDATES)
    assert candidates == [
        {HYPERPARAMETER_LEAF_SIZE: leaf_size}
        for leaf_size in sorted(DECISION_TREE_LEAF_SIZE_CANDIDATES)
    ]


def test_recommends_the_largest_leaf_inside_the_band_not_the_argmax() -> None:
    trials = (
        build_leaf_trial(1, 0.40, 0.04),
        build_leaf_trial(10, 0.90, 0.04),
        build_leaf_trial(30, 0.89, 0.04),
    )
    sweep = LeafSizeSweepSearch()
    banded = {
        trial.hyperparameters[HYPERPARAMETER_LEAF_SIZE]: trial.is_within_band
        for trial in sweep.rank_trials(trials)
    }
    recommended = sweep.recommend(trials)
    assert banded == {1: False, 10: True, 30: True}
    assert recommended.hyperparameters[HYPERPARAMETER_LEAF_SIZE] == 30
    assert recommended.rank == 2


def test_recommends_the_argmax_when_it_is_alone_in_the_band() -> None:
    trials = (
        build_leaf_trial(10, 0.90, 0.001),
        build_leaf_trial(30, 0.50, 0.001),
    )
    recommended = LeafSizeSweepSearch().recommend(trials)
    assert recommended.hyperparameters[HYPERPARAMETER_LEAF_SIZE] == 10
    assert recommended.rank == 1


def test_an_unscored_candidate_cannot_be_recommended() -> None:
    trials = (
        build_leaf_trial(10, 0.90, 0.04),
        build_leaf_trial(50, None),
    )
    recommended = LeafSizeSweepSearch().recommend(trials)
    assert recommended.hyperparameters[HYPERPARAMETER_LEAF_SIZE] == 10


def test_the_sweep_is_never_abandoned() -> None:
    trials = tuple(build_leaf_trial(leaf_size, 0.5) for leaf_size in (1, 5, 10))
    assert LeafSizeSweepSearch().should_abandon(trials) is False


def test_the_grid_identifies_itself_to_the_registry() -> None:
    grid = LeafSizeBagCountGridSearch()
    assert grid.learner_key == LEARNER_KEY_RANDOM_FOREST
    assert grid.search_key == SEARCH_KEY_LEAF_SIZE_BAG_COUNT_GRID
    assert grid.repeat_count == RANDOM_FOREST_REPEAT_COUNT


def test_enumerates_the_full_grid_with_leaf_size_varying_fastest() -> None:
    candidates = list(LeafSizeBagCountGridSearch().enumerate_candidates())
    expected = [
        {HYPERPARAMETER_LEAF_SIZE: leaf_size, HYPERPARAMETER_BAGS: bags}
        for bags in RANDOM_FOREST_BAG_COUNT_CANDIDATES
        for leaf_size in RANDOM_FOREST_LEAF_SIZE_CANDIDATES
    ]
    assert len(candidates) == len(RANDOM_FOREST_LEAF_SIZE_CANDIDATES) * len(
        RANDOM_FOREST_BAG_COUNT_CANDIDATES
    )
    assert candidates == expected


def test_the_grid_recommends_the_argmax_of_the_mean() -> None:
    trials = (
        build_grid_trial(5, 20, 0.50),
        build_grid_trial(30, 50, 0.90),
    )
    recommended = LeafSizeBagCountGridSearch().recommend(trials)
    assert recommended.hyperparameters == {
        HYPERPARAMETER_LEAF_SIZE: 30,
        HYPERPARAMETER_BAGS: 50,
    }
    assert recommended.rank == 1


def test_breaks_a_tie_toward_fewer_bags() -> None:
    trials = (
        build_grid_trial(5, 50, 0.90),
        build_grid_trial(5, 20, 0.90),
        build_grid_trial(12, 20, 0.40),
    )
    recommended = LeafSizeBagCountGridSearch().recommend(trials)
    assert recommended.hyperparameters[HYPERPARAMETER_BAGS] == 20
    assert recommended.rank == 2


def test_breaks_a_tie_at_equal_bags_toward_the_larger_leaf() -> None:
    trials = (
        build_grid_trial(5, 20, 0.90),
        build_grid_trial(30, 20, 0.90),
    )
    recommended = LeafSizeBagCountGridSearch().recommend(trials)
    assert recommended.hyperparameters[HYPERPARAMETER_LEAF_SIZE] == 30


def test_a_merely_indistinguishable_score_does_not_win_the_tie_break() -> None:
    trials = (
        build_trial({HYPERPARAMETER_LEAF_SIZE: 30, HYPERPARAMETER_BAGS: 50}, 0.90, 0.04),
        build_trial({HYPERPARAMETER_LEAF_SIZE: 5, HYPERPARAMETER_BAGS: 20}, 0.89, 0.04),
    )
    recommended = LeafSizeBagCountGridSearch().recommend(trials)
    assert recommended.hyperparameters[HYPERPARAMETER_BAGS] == 50
    assert recommended.rank == 1


def test_the_grid_is_never_abandoned() -> None:
    trials = (build_grid_trial(5, 20, 0.5),)
    assert LeafSizeBagCountGridSearch().should_abandon(trials) is False


def test_the_q_learning_schedule_identifies_itself_to_the_registry() -> None:
    search = QLearningScheduleSearch()
    assert search.learner_key == LEARNER_KEY_Q_LEARNING
    assert search.search_key == SEARCH_KEY_Q_LEARNING_SCHEDULE
    assert search.repeat_count == Q_LEARNING_REPEAT_COUNT


def test_enumerates_the_full_schedule_product_cheapest_first() -> None:
    candidates = list(QLearningScheduleSearch().enumerate_candidates())
    expected = [
        {
            HYPERPARAMETER_ALPHA: alpha,
            HYPERPARAMETER_GAMMA: gamma,
            HYPERPARAMETER_RANDOM_ACTION_DECAY_RATE: decay_rate,
            HYPERPARAMETER_DYNA: dyna,
        }
        for dyna, alpha, gamma, decay_rate in product(
            Q_LEARNING_DYNA_CANDIDATES,
            Q_LEARNING_ALPHA_CANDIDATES,
            Q_LEARNING_GAMMA_CANDIDATES,
            Q_LEARNING_RAR_DECAY_CANDIDATES,
        )
    ]
    assert len(candidates) == (
        len(Q_LEARNING_ALPHA_CANDIDATES)
        * len(Q_LEARNING_GAMMA_CANDIDATES)
        * len(Q_LEARNING_RAR_DECAY_CANDIDATES)
        * len(Q_LEARNING_DYNA_CANDIDATES)
    )
    assert candidates == expected


def test_every_replay_free_combination_runs_before_any_replay_combination() -> None:
    dyna_values = [
        candidate[HYPERPARAMETER_DYNA]
        for candidate in QLearningScheduleSearch().enumerate_candidates()
    ]
    assert dyna_values == sorted(dyna_values)


def test_abandons_once_the_trial_cap_is_reached() -> None:
    search = QLearningScheduleSearch()
    completed = tuple(build_q_learning_trial(0, 0.5) for _ in range(Q_LEARNING_MAX_TRIALS - 1))
    assert search.should_abandon(completed) is False
    assert search.should_abandon((*completed, build_q_learning_trial(0, 0.5))) is True


def test_q_learning_recommends_the_argmax_of_the_mean() -> None:
    trials = (
        build_q_learning_trial(0, 0.40),
        build_q_learning_trial(50, 0.90),
    )
    recommended = QLearningScheduleSearch().recommend(trials)
    assert recommended.hyperparameters[HYPERPARAMETER_DYNA] == 50
    assert recommended.rank == 1


def test_breaks_a_tie_toward_no_replay() -> None:
    trials = (
        build_q_learning_trial(50, 0.90),
        build_q_learning_trial(0, 0.90),
    )
    recommended = QLearningScheduleSearch().recommend(trials)
    assert recommended.hyperparameters[HYPERPARAMETER_DYNA] == 0
    assert recommended.rank == 2


def test_training_continues_while_the_change_per_epoch_still_shrinks() -> None:
    changes = tuple(1.0 - index * 0.1 for index in range(Q_LEARNING_PATIENCE_EPOCHS + 2))
    assert QLearningScheduleSearch().should_stop_training(changes) is False


def test_training_continues_until_patience_has_epochs_to_judge() -> None:
    changes = (1.0,) * Q_LEARNING_PATIENCE_EPOCHS
    assert QLearningScheduleSearch().should_stop_training(changes) is False


def test_training_stops_once_the_change_has_not_shrunk_for_patience_epochs() -> None:
    changes = (1.0, *((0.5,) * (Q_LEARNING_PATIENCE_EPOCHS + 1)))
    assert QLearningScheduleSearch().should_stop_training(changes) is True


def test_training_stops_at_the_epoch_budget() -> None:
    changes = tuple(1.0 / (index + 1) for index in range(Q_LEARNING_EPOCH_BUDGET))
    search = QLearningScheduleSearch()
    assert search.epoch_budget == Q_LEARNING_EPOCH_BUDGET
    assert search.should_stop_training(changes) is True


def test_the_null_object_identifies_itself_to_the_registry() -> None:
    null_search = NoSearchRequired()
    assert null_search.learner_key == LEARNER_KEY_LINEAR_REGRESSION
    assert null_search.search_key == SEARCH_KEY_NONE
    assert null_search.repeat_count == SINGLE_FIT_REPEAT_COUNT


def test_yields_exactly_the_versions_resolved_hyperparameters() -> None:
    resolved: dict[str, int | float] = {HYPERPARAMETER_LEAF_SIZE: 5}
    bound = NoSearchRequired().bind_resolved_hyperparameters(resolved)
    assert list(bound.enumerate_candidates()) == [resolved]


def test_binding_leaves_the_registered_instance_unbound(
    populated_registry: HyperparameterSearchRegistry,
) -> None:
    registered = populated_registry.get(LEARNER_KEY_LINEAR_REGRESSION)
    registered.bind_resolved_hyperparameters({HYPERPARAMETER_LEAF_SIZE: 5})
    assert list(registered.enumerate_candidates()) == [{}]


def test_a_family_with_nothing_to_search_yields_one_candidate() -> None:
    assert len(list(NoSearchRequired().enumerate_candidates())) == 1


def test_recommends_its_single_trial() -> None:
    trials = (build_trial({}, 0.42),)
    assert NoSearchRequired().recommend(trials) is trials[0]


def test_is_never_abandoned() -> None:
    assert NoSearchRequired().should_abandon((build_trial({}, 0.42),)) is False
