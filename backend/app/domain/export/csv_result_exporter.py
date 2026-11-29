"""The Phase 1 exporter (S-24.16) with the formula-injection guard of S-14.

A spreadsheet treats a field beginning with `=`, `+`, `-`, `@`, a tab or a
carriage return as a formula, so every such field is prefixed with a single
quote before it is written. The guard is applied here rather than at the
repository, because it is a property of this format and not of the data.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterator

from app.constants.export import (
    CSV_FILE_EXTENSION,
    CSV_MEDIA_TYPE,
    EXPORTER_KEY_CSV,
    FORMULA_GUARD_PREFIX,
    FORMULA_PREFIXES,
)
from app.domain.export.result_exporter import ResultExporter
from app.models.api.export_dataset import ExportDataset

CSV_LABEL = "CSV"
TEXT_ENCODING = "utf-8"


def guard_against_formula_injection(value: object) -> str:
    """The one place the guard is applied, so no caller can forget it."""
    text = "" if value is None else str(value)
    if text.startswith(FORMULA_PREFIXES):
        return f"{FORMULA_GUARD_PREFIX}{text}"
    return text


class CsvResultExporter(ResultExporter):
    @property
    def key(self) -> str:
        return EXPORTER_KEY_CSV

    @property
    def label(self) -> str:
        return CSV_LABEL

    @property
    def media_type(self) -> str:
        return CSV_MEDIA_TYPE

    @property
    def file_extension(self) -> str:
        return CSV_FILE_EXTENSION

    def stream(self, dataset: ExportDataset) -> Iterator[bytes]:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow([guard_against_formula_injection(name) for name in dataset.columns])
        yield self._drain(buffer)
        for row in dataset.rows:
            writer.writerow([guard_against_formula_injection(field) for field in row])
            yield self._drain(buffer)

    @staticmethod
    def _drain(buffer: io.StringIO) -> bytes:
        encoded = buffer.getvalue().encode(TEXT_ENCODING)
        buffer.seek(0)
        buffer.truncate(0)
        return encoded
