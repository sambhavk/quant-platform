"""A learner that also reports how strongly it believes each prediction
(S-6.6). MLStrategy's confidence filter depends on this narrower Protocol, so
a family that cannot express a confidence simply does not satisfy it.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy

from app.domain.learners.learner import Learner


@runtime_checkable
class ConfidenceLearner(Learner, Protocol):
    def query_with_confidence(self, points: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray]:
        """Returns the predictions and a per-prediction confidence in [0, 1]."""
        ...
