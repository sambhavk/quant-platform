"""Turn a continuous feature frame into one state index per bar (S-6.7).

Required only by learners whose definition sets requires_discretized_features
(today, q_learning). An equal-width or clustering discretizer is additive
(S-24.7).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
import pandas as pd


class FeatureDiscretizer(ABC):
    @abstractmethod
    def fit(self, frame: pd.DataFrame) -> None:
        """Learns the bin edges. Must be called on training rows only."""

    @abstractmethod
    def transform(self, frame: pd.DataFrame) -> pd.Series:
        """Applies the fitted edges, returning one integer state per row."""

    @property
    @abstractmethod
    def state_count(self) -> int: ...

    @property
    @abstractmethod
    def edges(self) -> dict[str, np.ndarray]:
        """The fitted edges, for persisting in an artifact or sharing across
        the trials of one search (S-6.17)."""

    @abstractmethod
    def restore(self, edges: dict[str, np.ndarray]) -> None:
        """Reinstates edges fitted elsewhere, in place of calling fit
        again (S-6.17)."""
