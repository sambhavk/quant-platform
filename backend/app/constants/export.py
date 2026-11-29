"""Result-export constants (S-24.16, S-14).

The exporter key, its media type and the formula-injection guard characters
live here so neither the exporter nor the router spells one inline.
"""

from __future__ import annotations

from typing import Final

EXPORTER_KEY_CSV: Final = "csv"
DEFAULT_EXPORT_FORMAT: Final = EXPORTER_KEY_CSV

CSV_MEDIA_TYPE: Final = "text/csv"
CSV_FILE_EXTENSION: Final = "csv"

# S-14: a field beginning with one of these is read as a formula by a
# spreadsheet, so it is quoted before it is written.
FORMULA_PREFIXES: Final[tuple[str, ...]] = ("=", "+", "-", "@", "\t", "\r")
FORMULA_GUARD_PREFIX: Final = "'"

DATASET_EQUITY_CURVE: Final = "equity_curve"
DATASET_TRADES: Final = "trades"
DATASET_METRICS: Final = "metrics"
EXPORT_DATASETS: Final[tuple[str, ...]] = (
    DATASET_EQUITY_CURVE,
    DATASET_TRADES,
    DATASET_METRICS,
)

CONTENT_DISPOSITION_HEADER: Final = "Content-Disposition"
CONTENT_DISPOSITION_TEMPLATE: Final = 'attachment; filename="{filename}"'
EXPORT_FILENAME_TEMPLATE: Final = "run-{run_id}-{dataset}.{extension}"
