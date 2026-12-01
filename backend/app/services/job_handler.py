"""What one job type does (S-6.18). The worker resolves a handler from the
registry and holds no branch on job_type (S-24.17)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel

from app.services.progress_reporter import ProgressReporter


class JobHandler(ABC):
    @property
    @abstractmethod
    def job_type(self) -> str: ...

    @property
    @abstractmethod
    def payload_model(self) -> type[BaseModel]:
        """The model the worker validates the stored payload against before
        the handler sees it, so a malformed payload fails with a named field
        rather than inside the work."""

    @abstractmethod
    def execute(
        self, payload: dict[str, Any], progress: ProgressReporter, job_id: int
    ) -> dict[str, Any]:
        """`job_id` is the row this execution belongs to. A handler that
        enqueues a follow-up job keys it on that id, so a retry of the same
        row cannot queue the follow-up twice (S-25.2 G-5)."""
