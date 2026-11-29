"""What POST /api/runs accepts (S-8.6): the backtest request of S-6.16 plus an
idempotency key.

The key is an API concern and not part of what a run was asked for, so it is
added here and stripped before the job payload is written.
"""

from __future__ import annotations

from pydantic import ConfigDict, Field

from app.models.api.backtest_request import BacktestRequest


class BacktestSubmitRequest(BacktestRequest):
    model_config = ConfigDict(extra="forbid", frozen=True)

    idempotency_key: str | None = Field(default=None, min_length=1)

    def to_backtest_request(self) -> BacktestRequest:
        """The payload the backtest job handler validates, without the key."""
        fields = self.model_dump(exclude={"idempotency_key"})
        return BacktestRequest.model_validate(fields)
