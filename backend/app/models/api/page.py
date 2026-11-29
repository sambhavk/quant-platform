"""The one collection envelope every list endpoint returns (S-8.1)."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel, ConfigDict

from app.constants.endpoints import DEFAULT_PAGE_LIMIT, DEFAULT_PAGE_OFFSET

ItemT = TypeVar("ItemT")


class Page[ItemT](BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ItemT]
    total: int
    limit: int = DEFAULT_PAGE_LIMIT
    offset: int = DEFAULT_PAGE_OFFSET
