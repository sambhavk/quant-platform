"""Build a learner from a definition, a hyperparameter mapping and a generator
(S-6.22.4).

A stochastic family takes `random_state` and a deterministic one does not, and
nothing in LearnerDefinition says which. Rather than add a flag that would
have to be kept in step with every constructor, the generator is offered only
to a factory whose signature accepts it. The alternative - passing it blindly -
would break the deterministic families, and declaring a flag would be a second
source of truth for something the constructor already states.
"""

from __future__ import annotations

import inspect
from typing import Any

from numpy.random import Generator

from app.domain.learners.learner import Learner
from app.domain.learners.learner_definition import LearnerDefinition

RANDOM_STATE_ARGUMENT = "random_state"


def construct_learner(
    definition: LearnerDefinition,
    hyperparameters: dict[str, Any],
    random_state: Generator,
) -> Learner:
    arguments = dict(hyperparameters)
    if _accepts_random_state(definition):
        arguments[RANDOM_STATE_ARGUMENT] = random_state
    return definition.factory(**arguments)


def _accepts_random_state(definition: LearnerDefinition) -> bool:
    try:
        signature = inspect.signature(definition.factory)
    except (TypeError, ValueError):
        return False
    return RANDOM_STATE_ARGUMENT in signature.parameters
