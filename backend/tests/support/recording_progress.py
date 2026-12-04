"""A ProgressReporter that records instead of writing a job row."""

from __future__ import annotations

from typing import Any


class RecordingProgress:
    def __init__(self, cancelled: bool = False) -> None:
        self.fractions: list[float] = []
        self.details: list[dict[str, Any]] = []
        self._cancelled = cancelled

    def report(self, fraction: float, detail: dict[str, Any] | None = None) -> None:
        self.fractions.append(fraction)
        if detail is not None:
            self.details.append(detail)

    def raise_if_cancelled(self) -> None:
        if self._cancelled:
            raise RuntimeError("cancelled")
