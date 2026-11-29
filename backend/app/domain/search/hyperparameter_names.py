"""The hyperparameter names a search method may put on a candidate (S-24.19).

A member yields only names its family's ParameterSpec tuple declares, so these
mirror the specs registered in `app/domain/learners/builtin_learners.py`. They
live beside the search methods because two members share `leaf_size` and the
name must read the same in both.
"""

from __future__ import annotations

from typing import Final

HYPERPARAMETER_LEAF_SIZE: Final = "leaf_size"
HYPERPARAMETER_BAGS: Final = "bags"
HYPERPARAMETER_ALPHA: Final = "alpha"
HYPERPARAMETER_GAMMA: Final = "gamma"
HYPERPARAMETER_RANDOM_ACTION_DECAY_RATE: Final = "random_action_decay_rate"
HYPERPARAMETER_DYNA: Final = "dyna"
