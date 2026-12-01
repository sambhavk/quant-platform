"""Stored indicator configurations and the pins strategy versions hold on them
(S-25.2 G-1).

One abstraction covers both tables because they are one aggregate: a
configuration's state on the Versions tab is a function of how many versions
pin it, and the delete that the tab offers is refused by the same count. The
pins themselves are written by the strategy repository, inside the transaction
that inserts the version row; everything here reads them.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.indicator_config_record import IndicatorConfigRecord
from app.models.api.indicator_config_usage import IndicatorConfigUsage


class IndicatorConfigRepository(ABC):
    @abstractmethod
    def get(self, indicator_config_id: int) -> IndicatorConfigRecord:
        """Raises UnknownIndicatorConfigError when the id resolves to no row."""

    @abstractmethod
    def get_many(self, indicator_config_ids: tuple[int, ...]) -> tuple[IndicatorConfigRecord, ...]:
        """In the order the ids were given. Raises UnknownIndicatorConfigError
        naming the first id that resolves to no row, so a strategy config that
        points at a deleted configuration fails as one error and not as a
        silently shorter feature set."""

    @abstractmethod
    def get_active(self, indicator_key: str) -> IndicatorConfigRecord | None:
        """The one configuration carrying is_active, or None when the
        indicator has never been configured."""

    @abstractmethod
    def list_active(self) -> tuple[IndicatorConfigRecord, ...]:
        """Every indicator's active configuration, ordered by indicator key."""

    @abstractmethod
    def list_for_indicator(self, indicator_key: str) -> tuple[IndicatorConfigRecord, ...]:
        """Every version of one indicator, newest version number first."""

    @abstractmethod
    def insert_active(self, record: IndicatorConfigRecord) -> IndicatorConfigRecord:
        """Clears the previous active flag and inserts `record` as the active
        configuration in one transaction, taking the next version number for
        the indicator. `record.version_number` and `record.id` are ignored."""

    @abstractmethod
    def delete(self, indicator_key: str, version_number: int) -> None:
        """Raises UnknownIndicatorConfigError when there is no such version,
        IndicatorConfigActiveError when it is the active one, and
        IndicatorConfigInUseError when a strategy version pins it."""

    @abstractmethod
    def pinned_counts(self, indicator_key: str | None = None) -> dict[int, int]:
        """Strategy versions per configuration id, for one indicator or for
        every indicator when no key is given. A configuration nothing pins is
        absent rather than zero, so a caller reads it with a default."""

    @abstractmethod
    def pinned_counts_by_indicator(self) -> dict[str, int]:
        """Strategy versions per indicator key, across every configuration,
        for the registry list's "pinned by" column."""

    @abstractmethod
    def version_counts(self) -> dict[str, int]:
        """Stored configurations per indicator key, for the registry list's
        version count."""

    @abstractmethod
    def list_usages(self, indicator_key: str) -> tuple[IndicatorConfigUsage, ...]:
        """Every strategy version pinned to any configuration of one
        indicator, newest strategy version first."""

    @abstractmethod
    def list_pins_for_version(self, strategy_version_id: int) -> tuple[IndicatorConfigUsage, ...]:
        """The pins one strategy version holds, in column-name order."""
