"""One persisted model, in memory (S-6.17).

A dataclass rather than a Pydantic model because it carries numpy arrays. The
learner state is named arrays only - never a pickled object - so reading an
artifact cannot execute code (S-14); a scalar hyperparameter travels as a 0-d
array, which is what the archive gives back.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

import numpy

ARTIFACT_FORMAT_VERSION: Final = 1
MAXIMUM_ARTIFACT_FORMAT_VERSION: Final = ARTIFACT_FORMAT_VERSION


@dataclass(frozen=True, slots=True)
class TrainedArtifact:
    learner_key: str
    learner_state: dict[str, numpy.ndarray]
    feature_columns: tuple[str, ...]
    discretizer_edges: dict[str, numpy.ndarray] | None
    buy_threshold: float
    sell_threshold: float
    trained_rows: int
    format_version: int = field(default=ARTIFACT_FORMAT_VERSION)
