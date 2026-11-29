"""What an endpoint that enqueues work returns (S-8.1): the job to poll, and
which kind of job it turned out to be, so a client knows whether a search or a
direct fit was started."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class JobAcceptedResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: int
    job_type: str
    status: str
