"""Turn a price series into supervised labels or per-bar rewards (S-6.7).

label_kind is on the builder so TrainingDataBuilder can pair it with a
compatible learner without either knowing about the other.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from app.domain.indicators.parameter_spec import ParameterSpec
from app.models.api.label_result import LabelResult


class LabelBuilder(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @property
    @abstractmethod
    def label_kind(self) -> str: ...

    @property
    @abstractmethod
    def parameters(self) -> tuple[ParameterSpec, ...]: ...

    @abstractmethod
    def build(self, prices: pd.Series, impact: float) -> LabelResult: ...
