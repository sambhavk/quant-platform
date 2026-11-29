"""The query vocabulary every collection endpoint shares (S-8.1).

`limit` defaults to 50 and is refused above 200, and the envelope is built in
one place so no endpoint invents its own shape.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated

from fastapi import Query

from app.constants.endpoints import (
    DEFAULT_PAGE_LIMIT,
    DEFAULT_PAGE_OFFSET,
    MAXIMUM_PAGE_LIMIT,
)
from app.models.api.page import Page

MINIMUM_PAGE_LIMIT = 1

LimitQuery = Annotated[
    int, Query(ge=MINIMUM_PAGE_LIMIT, le=MAXIMUM_PAGE_LIMIT, description="Page size")
]
OffsetQuery = Annotated[int, Query(ge=DEFAULT_PAGE_OFFSET, description="Rows to skip")]


def paginate[ItemT](items: Sequence[ItemT], total: int, limit: int, offset: int) -> Page[ItemT]:
    return Page[ItemT](items=list(items), total=total, limit=limit, offset=offset)


def slice_in_memory[ItemT](
    items: Sequence[ItemT], limit: int, offset: int
) -> tuple[Sequence[ItemT], int]:
    """For a collection that is already in memory - a registry's members -
    where paging at the database is not an option."""
    return items[offset : offset + limit], len(items)


DEFAULT_LIMIT = DEFAULT_PAGE_LIMIT
DEFAULT_OFFSET = DEFAULT_PAGE_OFFSET
