"""The fitted-ready arrays for one date span (S-6.17).

dropped_row_count is reported rather than hidden so a caller can check that
the span it asked for is the span it got: the trailing rows whose labels would
read beyond the span are dropped, and a silent drop would look like a shorter
training set.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy


@dataclass(frozen=True, slots=True)
class TrainingFrames:
    features: numpy.ndarray
    labels: numpy.ndarray
    feature_columns: tuple[str, ...]
    discretizer_edges: dict[str, numpy.ndarray] | None
    row_count: int
    dropped_row_count: int
    # The thresholds the labels were cut at. They travel with the frames
    # because a regression learner's prediction is a forward return and only
    # these two numbers turn it into a position, so the artifact has to carry
    # them (S-6.10 step 4, S-6.17).
    buy_threshold: float
    sell_threshold: float
