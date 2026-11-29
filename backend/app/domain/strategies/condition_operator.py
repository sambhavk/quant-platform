"""One comparison a rule condition can make (S-6.9).

RuleEvaluator holds no operator logic: it resolves the key through the
registry and delegates, so a new operator is one file and one registration
line (S-24.10).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


class ConditionOperator(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @property
    @abstractmethod
    def label(self) -> str: ...

    @abstractmethod
    def apply(self, series: pd.Series, threshold: float) -> pd.Series:
        """Returns a boolean series on the input's index."""
