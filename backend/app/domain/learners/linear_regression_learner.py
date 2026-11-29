"""LinearRegressionLearner (S-6.6.1), ported from the user's ML4T
`assess_learners/LinRegLearner.py`. The ones-column trick and the lstsq call
are unchanged; the two guards are the only additions (S-25.2).
"""

from __future__ import annotations

import numpy

from app.constants.learners import LEARNER_KEY_LINEAR_REGRESSION
from app.exceptions.degenerate_design_matrix_error import DegenerateDesignMatrixError
from app.exceptions.untrained_learner_error import UntrainedLearnerError


class LinearRegressionLearner:
    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose
        self._coefficients: numpy.ndarray | None = None

    def add_evidence(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> None:
        row_count, column_count = data_x.shape
        required_rows = column_count + 1
        if row_count < required_rows:
            raise DegenerateDesignMatrixError(
                details={
                    "learner": LEARNER_KEY_LINEAR_REGRESSION,
                    "rows": row_count,
                    "required_rows": required_rows,
                }
            )
        design_matrix = numpy.ones([row_count, column_count + 1])
        design_matrix[:, 0:column_count] = data_x
        self._coefficients = numpy.linalg.lstsq(design_matrix, data_y, rcond=None)[0]

    def query(self, points: numpy.ndarray) -> numpy.ndarray:
        coefficients = self._trained_coefficients()
        return numpy.asarray(points @ coefficients[:-1] + coefficients[-1])

    @property
    def fitted_coefficients(self) -> numpy.ndarray:
        """The fitted state a LearnerSerializer persists (S-6.17)."""
        return self._trained_coefficients()

    def restore_coefficients(self, coefficients: numpy.ndarray) -> None:
        """Reinstates the fitted state a LearnerSerializer read back (S-6.17)."""
        self._coefficients = numpy.asarray(coefficients, dtype=float)

    def _trained_coefficients(self) -> numpy.ndarray:
        if self._coefficients is None:
            raise UntrainedLearnerError(details={"learner": LEARNER_KEY_LINEAR_REGRESSION})
        return self._coefficients
