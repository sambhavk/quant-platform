"""Where a model artifact lives and what it must hash to (S-6.17).

The path is relative to the configured artifact directory, so moving the
directory does not invalidate a stored row, and the digest travels with it so
every read can prove the bytes are the ones that were written (AC-ml-4).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ArtifactLocation:
    relative_path: str
    sha256: str
