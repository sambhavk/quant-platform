"""The majority-label rule shared by the classification trees and the bagging
ensemble, copied from the user's ML4T
`p8_strategy_evaluation/strategy_evaluation/RTLearner.py::compute_label_mode`.

It is a function rather than a class because it holds no state; both call
sites import it so the tie rule is stated once.
"""

from __future__ import annotations

import numpy

from app.constants.learners import TIE_BREAK_LABEL


def compute_label_mode(labels: numpy.ndarray) -> float:
    """Returns the most frequent label, or TIE_BREAK_LABEL when the top count
    is shared."""
    values, counts = numpy.unique(labels, return_counts=True)
    is_tied = numpy.count_nonzero(counts == counts.max()) > 1
    if is_tied:
        return float(TIE_BREAK_LABEL)
    return float(values[numpy.argmax(counts)])
