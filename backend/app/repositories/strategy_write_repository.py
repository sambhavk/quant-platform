"""Writing strategies and their versions (S-6.16, S-7.5, S-8.5).

Separate from StrategyReadRepository because the services that run a strategy
need only the version view, and depending on a write surface they never call
would let a change to it reach them. There is no update method for a version:
versions are immutable, and the API has no PATCH for them (S-7.5).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.models.api.strategy_aggregates import StrategyAggregates
from app.models.api.strategy_summary import StrategySummary
from app.models.api.strategy_version_summary import StrategyVersionSummary


class StrategyWriteRepository(ABC):
    @abstractmethod
    def create(
        self, strategy: StrategySummary, version: StrategyVersionSummary | None = None
    ) -> StrategySummary:
        """Inserts the strategy and, when one is given, its first version and
        the pointer from one to the other, in one transaction.

        A strategy may be created with no version at all: that is the draft
        the Strategies table shows as `draft_only`, and the first save of a
        version makes it v1 (decision D-A). Raises StrategyNameTakenError when
        another unarchived strategy already carries the name."""

    @abstractmethod
    def add_version(
        self, strategy_id: int, version: StrategyVersionSummary
    ) -> StrategyVersionSummary:
        """Inserts the version with the next version_number for the strategy
        and points current_version_id at it, in one transaction. Raises
        StrategyNotFoundError when the strategy does not exist."""

    @abstractmethod
    def list_strategies(
        self,
        limit: int,
        offset: int,
        kind: str | None = None,
        include_archived: bool = False,
    ) -> tuple[StrategySummary, ...]:
        """Newest first, without the versions."""

    @abstractmethod
    def list_aggregates(self, strategy_ids: Sequence[int]) -> dict[int, StrategyAggregates]:
        """The counts and flags the Strategies table prints, keyed by strategy
        id, read for a whole page in one query (S-25.2 G-3). A strategy id
        with no row is absent from the result."""

    @abstractmethod
    def count_strategies(self, kind: str | None = None, include_archived: bool = False) -> int: ...

    @abstractmethod
    def list_versions(
        self, strategy_id: int, limit: int, offset: int
    ) -> tuple[StrategyVersionSummary, ...]:
        """Newest first. Raises StrategyNotFoundError when the strategy does
        not exist."""

    @abstractmethod
    def count_versions(self, strategy_id: int) -> int: ...

    @abstractmethod
    def get_with_versions(self, strategy_id: int) -> StrategySummary:
        """The strategy with its versions, newest first. Raises
        StrategyNotFoundError when the id resolves to no row."""

    @abstractmethod
    def archive(self, strategy_id: int) -> StrategySummary:
        """Sets archived_at. Archiving is one-way: raises
        StrategyAlreadyArchivedError when the strategy is archived already."""
