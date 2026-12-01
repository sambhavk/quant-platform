"""The progress and cancellation seam every long-running service depends on
(S-6.18). Services depend on this protocol, not on the job-backed
implementation, so a unit test passes a recorder and no job row is needed."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ProgressReporter(Protocol):
    def report(self, fraction: float, detail: dict[str, Any] | None = None) -> None:
        """`detail` is the counters behind the fraction - "trial 11 / 15 · fit
        53 / 75" - which only the reporting service knows the shape of
        (S-25.2 G-5)."""

    def raise_if_cancelled(self) -> None:
        """Raises JobCancelledError when the job row has cancel_requested."""
