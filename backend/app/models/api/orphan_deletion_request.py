"""Which orphan file to delete (S-25.2 G-6).

A body rather than a query string, because the value is a path and a path in a
URL is a path somebody will get wrong. The service refuses anything the
reconciliation walk has not just called an orphan, so this model validates the
shape and nothing else.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class OrphanDeletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    relative_path: str = Field(min_length=1)
