"""LearnerSerializer for the linear_regression family (S-6.17).

A fitted linear regression is its coefficient vector and nothing else, so the
state is one named array.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy

from app.constants.learners import LEARNER_KEY_LINEAR_REGRESSION
from app.domain.learners.learner_serializer import LearnerSerializer
from app.domain.learners.linear_regression_learner import LinearRegressionLearner

STATE_KEY_COEFFICIENTS = "coefficients"


class LinearRegressionSerializer(LearnerSerializer[LinearRegressionLearner]):
    @property
    def learner_key(self) -> str:
        return LEARNER_KEY_LINEAR_REGRESSION

    def to_state(self, learner: LinearRegressionLearner) -> dict[str, numpy.ndarray]:
        return {STATE_KEY_COEFFICIENTS: learner.fitted_coefficients}

    def from_state(
        self, state: Mapping[str, numpy.ndarray], parameters: Mapping[str, object]
    ) -> LinearRegressionLearner:
        del parameters  # the coefficient vector is the whole model
        learner = LinearRegressionLearner()
        learner.restore_coefficients(state[STATE_KEY_COEFFICIENTS])
        return learner
