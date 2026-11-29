"""Quantile binning with a mixed-radix state encoding (S-6.7).

The edges are learned on the training rows and then applied unchanged to the
evaluation rows. Refitting on the evaluation slice would let the evaluation
period decide its own bin boundaries, which is look-ahead by another route.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.constants.learners import DEFAULT_DISCRETIZER_BIN_COUNT
from app.domain.labeling.feature_discretizer import FeatureDiscretizer
from app.exceptions.unfitted_discretizer_error import UnfittedDiscretizerError

FIRST_BIN = 0
INTERIOR_EDGE_START = 1
INTERIOR_EDGE_END = -1


class QuantileDiscretizer(FeatureDiscretizer):
    def __init__(self, bin_count: int = DEFAULT_DISCRETIZER_BIN_COUNT) -> None:
        self._bin_count = bin_count
        self._edges: dict[str, np.ndarray] | None = None
        self._columns: tuple[str, ...] = ()

    @property
    def bin_count(self) -> int:
        return self._bin_count

    @property
    def state_count(self) -> int:
        return self._bin_count ** len(self._columns) if self._columns else 0

    @property
    def is_fitted(self) -> bool:
        return self._edges is not None

    def fit(self, frame: pd.DataFrame) -> None:
        edges: dict[str, np.ndarray] = {}
        for column in frame.columns:
            _, bin_edges = pd.qcut(
                frame[column], self._bin_count, labels=False, duplicates="drop", retbins=True
            )
            edges[str(column)] = np.asarray(bin_edges[INTERIOR_EDGE_START:INTERIOR_EDGE_END])
        self._edges = edges
        self._columns = tuple(str(column) for column in frame.columns)

    def restore(self, edges: dict[str, np.ndarray]) -> None:
        """Reinstate edges that were fitted earlier and stored with a model
        artifact. A backtest must bin its features exactly as training did, so
        the edges travel with the model rather than being refitted."""
        self._edges = {column: np.asarray(values) for column, values in edges.items()}
        self._columns = tuple(edges)

    @property
    def edges(self) -> dict[str, np.ndarray]:
        if self._edges is None:
            raise UnfittedDiscretizerError(details={"reason": "edges_before_fit"})
        return dict(self._edges)

    def transform(self, frame: pd.DataFrame) -> pd.Series:
        if self._edges is None:
            raise UnfittedDiscretizerError(details={"reason": "transform_before_fit"})
        missing = [column for column in self._columns if column not in frame.columns]
        if missing:
            raise UnfittedDiscretizerError(
                details={"missing_columns": missing, "fitted_columns": list(self._columns)}
            )
        state = np.zeros(len(frame), dtype=np.int64)
        for position, column in enumerate(self._columns):
            bins = np.digitize(frame[column].to_numpy(), self._edges[column])
            clipped = np.clip(bins, FIRST_BIN, self._bin_count - 1)
            state += clipped * self._bin_count**position
        return pd.Series(state, index=frame.index, name="state")
