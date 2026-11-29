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
    def execute(self, payload: dict[str, Any], progress: ProgressReporter) -> dict[str, Any]: ...
