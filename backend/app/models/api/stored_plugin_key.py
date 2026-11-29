"""One plugin key as it is stored, with the column it came from (S-15.4)."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.api.plugin_key_location import PluginKeyLocation


@dataclass(frozen=True, slots=True)
class StoredPluginKey:
    location: PluginKeyLocation
    key: str
