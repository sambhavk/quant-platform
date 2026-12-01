"""The single call site that populates HyperparameterSearchRegistry (S-24.19).

A fifth model family arrives with its own search method in the same change: one
import and one register call here, and no edit anywhere else.
"""

from __future__ import annotations

from app.constants.learners import SEARCHING_LEARNER_KEYS
from app.domain.search.hyperparameter_search_registry import HyperparameterSearchRegistry
from app.domain.search.leaf_size_bag_count_grid_search import LeafSizeBagCountGridSearch
from app.domain.search.leaf_size_sweep_search import LeafSizeSweepSearch
from app.domain.search.no_search_required import NoSearchRequired
from app.domain.search.q_learning_schedule_search import QLearningScheduleSearch


def register_builtin_searches(registry: HyperparameterSearchRegistry) -> None:
    registry.register(NoSearchRequired())
    registry.register(LeafSizeSweepSearch())
    registry.register(LeafSizeBagCountGridSearch())
    registry.register(QLearningScheduleSearch())
    for learner_key in SEARCHING_LEARNER_KEYS:
        # "None - use the learner values" on the Search tab: every family that
        # has a method also offers skipping it, and the opt-out is the same
        # Null Object member rather than a flag the service branches on
        # (S-25.2 G-5).
        registry.register_alternative(NoSearchRequired(learner_key=learner_key))
