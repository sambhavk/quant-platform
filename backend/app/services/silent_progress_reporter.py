"""A progress reporter for work that has no job row to report against."""

from __future__ import annotations

from typing import Any


class SilentProgressReporter:
    """Satisfies the ProgressReporter seam and reports nothing.

    A fetch that happens inside a read - a plot asking for a span nobody has
    opened before - belongs to the request that triggered it, not to a job, so
    there is nothing to write a fraction to and nothing that can cancel it.
    """

    def report(self, fraction: float, detail: dict[str, Any] | None = None) -> None:
        """Deliberately empty: there is no job row holding this fraction."""
        del fraction, detail

    def raise_if_cancelled(self) -> None:
        """Deliberately empty: a read has no cancellation flag."""
