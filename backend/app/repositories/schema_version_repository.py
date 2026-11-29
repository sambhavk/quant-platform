"""The database's own record of which migration it is at (S-8.7)."""

from __future__ import annotations

from abc import ABC, abstractmethod


class SchemaVersionRepository(ABC):
    @abstractmethod
    def current_revision(self) -> str | None:
        """The stored Alembic revision, or None when the table holds no row.
        Raises DatabaseUnavailableError when the connection fails."""
