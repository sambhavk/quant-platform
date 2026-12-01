"""What the Storage tab reads about the artifact store (S-25.2 G-6).

`total_bytes` adds up only the files that are there: a row whose file has gone
contributes nothing, because the number is "how much disk is this using" and
not "how much did it use".
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.models.api.artifact_entry_response import ArtifactEntryResponse


class ArtifactStoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_count: int
    total_bytes: int
    is_reconciled: bool
    entries: list[ArtifactEntryResponse]
