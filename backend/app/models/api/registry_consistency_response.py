"""Whether every stored plugin key still resolves (S-15.4, S-25.2 G-6).

The Storage tab reports this rather than failing on it: a key that stopped
resolving means a registry member was removed while rows still name it, which
is a thing to see and decide about, not a reason to refuse the screen.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from app.models.api.stored_plugin_key import StoredPluginKey
from app.models.api.unregistered_key_response import UnregisteredKeyResponse


class RegistryConsistencyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_consistent: bool
    unregistered_keys: list[UnregisteredKeyResponse]

    @classmethod
    def from_findings(cls, findings: Sequence[StoredPluginKey]) -> RegistryConsistencyResponse:
        return cls(
            is_consistent=not findings,
            unregistered_keys=[UnregisteredKeyResponse.from_stored(one) for one in findings],
        )
