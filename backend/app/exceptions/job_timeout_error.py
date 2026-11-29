"""A job ran past its configured time limit.

Like JobCancelledError this is a control-flow signal rather than a
DomainError: the worker turns it into a failed job, and the S-10.2 table has
no code for it.
"""

from __future__ import annotations


class JobTimeoutError(Exception):
    def __init__(self, job_id: int, timeout_seconds: float) -> None:
        self.job_id = job_id
        self.timeout_seconds = timeout_seconds
        super().__init__(f"job {job_id} exceeded its timeout of {timeout_seconds}s")
