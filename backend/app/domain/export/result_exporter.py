"""One serialization of a result set (S-24.16).

A member owns its format and nothing else: the dataset it is handed is already
assembled, so Parquet, JSON or Excel is one new file plus one registration
line.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator

from app.models.api.export_dataset import ExportDataset


class ResultExporter(ABC):
    @property
    @abstractmethod
    def key(self) -> str: ...

    @property
    @abstractmethod
    def label(self) -> str: ...

    @property
    @abstractmethod
    def media_type(self) -> str: ...

    @property
    @abstractmethod
    def file_extension(self) -> str: ...

    @abstractmethod
    def stream(self, dataset: ExportDataset) -> Iterator[bytes]:
        """Yields the encoded export in chunks, so a long equity curve is
        never held in memory in full."""
