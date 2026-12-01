"""The first failure a search's fits raised (S-6.22).

A candidate whose every repeat raises is recorded with no score rather than
failing the search, so one unfittable combination does not cost the user the
other fourteen. When every candidate fails that way the search has nothing to
recommend and refuses - and until this existed, the refusal said only that no
trial produced a finite objective, while the reason it did not sat in a worker
log the person reading the Jobs screen never sees.

Only the first is kept. A systematic cause - a window the account cannot fund,
a feature column that is all nulls - raises the same way on every fit, so the
first one names it; keeping seventy-five copies would say nothing more.
"""

from __future__ import annotations

from typing import Any

from app.exceptions.domain_error import DomainError

NO_FAILURE: dict[str, Any] = {}
FAILURE_CODE_FIELD = "first_failure"
FAILURE_DETAIL_FIELD = "first_failure_detail"


class TrialFailureRecorder:
    def __init__(self) -> None:
        self._failure: dict[str, Any] = {}

    def record(self, failure: Exception) -> None:
        """Kept only if nothing is held yet, so the first fit's reason wins."""
        if self._failure:
            return
        if isinstance(failure, DomainError):
            self._failure = {
                FAILURE_CODE_FIELD: failure.error_code,
                FAILURE_DETAIL_FIELD: failure.details,
            }
            return
        # Anything the design did not anticipate: the type is what a reader
        # searches the worker log for, and its text is the only detail there is.
        self._failure = {
            FAILURE_CODE_FIELD: type(failure).__name__,
            FAILURE_DETAIL_FIELD: {"message": str(failure)},
        }

    @property
    def reported(self) -> dict[str, Any]:
        """The fields to merge into the refusal's details, or nothing when no
        fit raised - a search can end with no score because every candidate
        returned a non-finite number rather than because one raised."""
        return dict(self._failure)
