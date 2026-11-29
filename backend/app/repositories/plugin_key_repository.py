"""Reading the plugin keys the schema holds (S-15.4).

Its own repository rather than a method on each table's: the consistency check
asks one question of the whole schema, and spreading it over a dozen
repositories would make "which columns hold a key" a fact assembled from a
dozen places instead of stated in one.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.api.stored_plugin_key import StoredPluginKey


class PluginKeyRepository(ABC):
    @abstractmethod
    def distinct_keys(self) -> tuple[StoredPluginKey, ...]:
        """Every distinct key stored in every plugin column, in location and
        then key order, so one read answers the whole check."""
