"""One tabular result set on its way to an exporter (S-24.16).

A dataclass rather than a Pydantic model because `rows` is a lazy iterable:
an equity curve is streamed rather than materialized, and the exporter is the
only component that walks it.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExportDataset:
    name: str
    columns: tuple[str, ...]
    rows: Iterable[tuple[object, ...]]
