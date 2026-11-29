"""Named log events (S-15.1), so a log line is greppable by event name."""

from __future__ import annotations

from typing import Final

JOB_ENQUEUED: Final = "job.enqueued"
JOB_CLAIMED: Final = "job.claimed"
JOB_PROGRESS: Final = "job.progress"
JOB_SUCCEEDED: Final = "job.succeeded"
JOB_FAILED: Final = "job.failed"
JOB_CANCELLED: Final = "job.cancelled"
JOB_RELEASED_STALE: Final = "job.released_stale"
MARKET_DATA_SYMBOL_SYNCED: Final = "market_data.symbol_synced"
TRAINING_COMPLETED: Final = "training.completed"
BACKTEST_PERIOD_COMPLETED: Final = "backtest.period_completed"
STRATEGY_PARAMETERS_RESOLVED: Final = "strategy.parameters_resolved"
SEARCH_CANDIDATE_COMPLETED: Final = "search.candidate_completed"
SEARCH_RECOMMENDED: Final = "search.recommended"
MODEL_FIT_CONFIRMED: Final = "model.fit_confirmed"
HTTP_REQUEST: Final = "http.request"
STARTUP_REGISTRY_CHECKED: Final = "startup.registry_checked"
