"""What one bar upsert changed (S-6.4)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BarUpsertResult:
    bars_inserted: int
    bars_updated: int
