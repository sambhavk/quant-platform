"""The progress and cancellation seam every long-running service depends on
(S-6.18). Services depend on this protocol, not on the job-backed
implementation, so a unit test passes a recorder and no job row is needed."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class ProgressReporter(Protocol):
    def report(self, fraction: float) -> None: ...

    def raise_if_cancelled(self) -> None:
        """Raises JobCancelledError when the job row has cancel_requested."""
