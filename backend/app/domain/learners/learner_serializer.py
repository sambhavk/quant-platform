"""How one model family's fitted state becomes named arrays, and back
(S-6.17).

Every family supplies its own serializer, so persisting a model is a registry
lookup rather than an `if` chain over learner keys, and a fifth family is one
more file (S-24.5). The state is arrays only: nothing in the pipeline pickles
a learner, so a model file cannot execute code when it is read back.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping

import numpy

from app.domain.learners.learner import Learner


class LearnerSerializer[LearnerT: Learner](ABC):
    @property
    @abstractmethod
    def learner_key(self) -> str:
        """The LearnerRegistry key of the family this serializer handles."""

    @abstractmethod
    def to_state(self, learner: LearnerT) -> dict[str, numpy.ndarray]:
        """The fitted learner as named arrays, read through its public seam."""

    @abstractmethod
    def from_state(
        self, state: Mapping[str, numpy.ndarray], parameters: Mapping[str, object]
    ) -> LearnerT:
        """A learner restored from `to_state` output. `parameters` carries the
        version's resolved hyperparameters for a family whose constructor needs
        a value the state does not carry."""
