"""A job stopped because cancellation was requested.

Deliberately not a DomainError: cancellation is a control-flow signal the
worker acts on by writing the `cancelled` status, never an error returned over
HTTP, and the S-10.2 table has no code for it.
"""

from __future__ import annotations


class JobCancelledError(Exception):
    def __init__(self, job_id: int) -> None:
        self.job_id = job_id
        super().__init__(f"job {job_id} was cancelled")
