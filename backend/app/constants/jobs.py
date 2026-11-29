"""Job statuses and the job-type keys the shipped handlers register under
(S-11.6). The legal job-type set at runtime is JobHandlerRegistry's key space,
not this module: these names exist so no caller spells a key inline."""

from __future__ import annotations

from typing import Final

JOB_STATUS_QUEUED: Final = "queued"
JOB_STATUS_RUNNING: Final = "running"
JOB_STATUS_SUCCEEDED: Final = "succeeded"
JOB_STATUS_FAILED: Final = "failed"
JOB_STATUS_CANCELLED: Final = "cancelled"

JOB_STATUSES: Final[tuple[str, ...]] = (
    JOB_STATUS_QUEUED,
    JOB_STATUS_RUNNING,
    JOB_STATUS_SUCCEEDED,
    JOB_STATUS_FAILED,
    JOB_STATUS_CANCELLED,
)
TERMINAL_JOB_STATUSES: Final[tuple[str, ...]] = (
    JOB_STATUS_SUCCEEDED,
    JOB_STATUS_FAILED,
    JOB_STATUS_CANCELLED,
)

JOB_TYPE_MARKET_DATA_SYNC: Final = "market_data_sync"
JOB_TYPE_HYPERPARAMETER_SEARCH: Final = "hyperparameter_search"
JOB_TYPE_MODEL_FIT: Final = "model_fit"
JOB_TYPE_BACKTEST: Final = "backtest"

DEFAULT_WORKER_JOB_TYPES: Final[tuple[str, ...]] = (
    JOB_TYPE_MARKET_DATA_SYNC,
    JOB_TYPE_HYPERPARAMETER_SEARCH,
    JOB_TYPE_MODEL_FIT,
    JOB_TYPE_BACKTEST,
)
