"""Reading a strategy version for the services that run it (S-6.16)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.strategy_version_view import StrategyVersionView


class StrategyReadRepository(ABC):
    @abstractmethod
    def get_version_view(self, strategy_version_id: int) -> StrategyVersionView:
        """Raises StrategyVersionNotFoundError when the id resolves to no
        row."""
