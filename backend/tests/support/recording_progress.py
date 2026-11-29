"""A ProgressReporter that records instead of writing a job row."""

from __future__ import annotations


class RecordingProgress:
    def __init__(self, cancelled: bool = False) -> None:
        self.fractions: list[float] = []
        self._cancelled = cancelled

    def report(self, fraction: float) -> None:
        self.fractions.append(fraction)

    def raise_if_cancelled(self) -> None:
        if self._cancelled:
            raise RuntimeError("cancelled")
