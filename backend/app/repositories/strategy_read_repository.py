"""Reading a strategy version for the services that run it (S-6.16)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.models.api.strategy_version_label import StrategyVersionLabel
from app.models.api.strategy_version_view import StrategyVersionView


class StrategyReadRepository(ABC):
    @abstractmethod
    def list_version_labels(
        self, strategy_version_ids: Sequence[int]
    ) -> dict[int, StrategyVersionLabel]:
        """How each of those versions is named on screen, keyed by id. One
        read for a whole page of jobs, so naming them is not a query per row
        (S-25.2 G-6)."""

    @abstractmethod
    def get_version_view(self, strategy_version_id: int) -> StrategyVersionView:
        """Raises StrategyVersionNotFoundError when the id resolves to no
        row."""
