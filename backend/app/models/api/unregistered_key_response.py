"""One stored plugin key that no registry resolves (S-15.4, S-25.2 G-6)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.models.api.stored_plugin_key import StoredPluginKey


class UnregisteredKeyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: str
    key: str

    @classmethod
    def from_stored(cls, stored: StoredPluginKey) -> UnregisteredKeyResponse:
        """`location` is the `table.column` the enumeration already is: one
        readable string, so the owner of a stale key knows which rows to look
        at without a second field to keep in step."""
        return cls(location=str(stored.location), key=stored.key)
