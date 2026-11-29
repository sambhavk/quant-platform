"""ResultExporterRegistry (S-24.16). A key is only ever a dictionary lookup,
so an unknown export format is a handled error rather than an import."""

from __future__ import annotations

from app.domain.export.result_exporter import ResultExporter
from app.exceptions.unknown_export_format_error import UnknownExportFormatError


class ResultExporterRegistry:
    def __init__(self) -> None:
        self._exporters: dict[str, ResultExporter] = {}

    def register(self, exporter: ResultExporter) -> None:
        self._exporters[exporter.key] = exporter

    def get(self, key: str) -> ResultExporter:
        try:
            return self._exporters[key]
        except KeyError:
            raise UnknownExportFormatError(details={"format": key}) from None

    def all(self) -> tuple[ResultExporter, ...]:
        return tuple(self._exporters.values())


RESULT_EXPORTER_REGISTRY = ResultExporterRegistry()
