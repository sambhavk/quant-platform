"""The one contract every model family satisfies (S-6.6).

Everything downstream — the training data builder, the model fit service, the
ML strategy — depends on this Protocol and never on a concrete family, which
is what makes a fifth family a new file and a registration line (S-24.5).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy


@runtime_checkable
class Learner(Protocol):
    def add_evidence(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> None: ...

    def query(self, points: numpy.ndarray) -> numpy.ndarray: ...
