"""The single call site that populates ResultExporterRegistry (S-24.16)."""

from __future__ import annotations

from app.domain.export.csv_result_exporter import CsvResultExporter
from app.domain.export.result_exporter_registry import ResultExporterRegistry


def register_builtin_exporters(registry: ResultExporterRegistry) -> None:
    registry.register(CsvResultExporter())
