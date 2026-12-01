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
# A job that has not reached a terminal status yet, which is what "in flight"
# means to a screen asking whether a search is still running (S-25.2 G-3).
UNFINISHED_JOB_STATUSES: Final[tuple[str, ...]] = (JOB_STATUS_QUEUED, JOB_STATUS_RUNNING)

# The payload field every version-scoped job type carries, which is how the
# jobs table answers "is one of these versions busy" without a foreign key it
# cannot have: a payload is a job type's own document.
PAYLOAD_FIELD_STRATEGY_VERSION_ID: Final = "strategy_version_id"

# One job type with two callers: the lazy plan-then-plot path and the
# manual sync escape hatch. Both are the same vendor fetch over the same
# window, so a second type would only duplicate a handler (S-25.2 G-2).
JOB_TYPE_BAR_FETCH: Final = "bar_fetch"
JOB_TYPE_HYPERPARAMETER_SEARCH: Final = "hyperparameter_search"
JOB_TYPE_MODEL_FIT: Final = "model_fit"
JOB_TYPE_BACKTEST: Final = "backtest"

# How a worker names itself in `jobs.worker_id`, so a claimed row says which
# process holds it and `release_stale` has something to report (S-6.18).
WORKER_ID_PREFIX: Final = "worker"

DEFAULT_WORKER_JOB_TYPES: Final[tuple[str, ...]] = (
    JOB_TYPE_BAR_FETCH,
    JOB_TYPE_HYPERPARAMETER_SEARCH,
    JOB_TYPE_MODEL_FIT,
    JOB_TYPE_BACKTEST,
)

# The bar-fetch job's result document. A window the vendor has no bars for is
# not a failure and not a new status: it is a succeeded job whose result says
# nothing was written and why, which is the label the Jobs screen prints
# (S-25.2 G-2).
JOB_RESULT_BARS_WRITTEN: Final = "bars_written"
JOB_RESULT_REASON: Final = "reason"
JOB_REASON_NO_BARS_AT_VENDOR: Final = "no_bars_at_vendor"

# The counters a hyperparameter search reports beside its fraction, which the
# Jobs screen prints as "trial 11 / 15 · fit 53 / 75" (S-25.2 G-5). Names
# rather than positions, because every job type counts different things.
PROGRESS_DETAIL_TRIALS_DONE: Final = "trials_done"
PROGRESS_DETAIL_TRIALS_TOTAL: Final = "trials_total"
PROGRESS_DETAIL_FITS_DONE: Final = "fits_done"
PROGRESS_DETAIL_FITS_TOTAL: Final = "fits_total"

# How a payload is serialized into the jobs table: JSON mode, so a date or a
# Decimal is stored as the text the worker will read back (S-6.18). Here
# rather than beside the router helper, because a job handler that enqueues a
# follow-up job needs the same mode and may not import a router.
PAYLOAD_DUMP_MODE: Final = "json"

# The model-fit job's result document. The backtest id is None when the
# confirmation asked for no test-period run (S-25.2 G-5).
JOB_RESULT_TRAINED_MODEL_ID: Final = "trained_model_id"
JOB_RESULT_BACKTEST_JOB_ID: Final = "backtest_job_id"

# The idempotency key a model-fit job gives the test-period run it queues.
# Derived from the fit job's own id, so a worker that died mid-handler and had
# its row requeued does not leave two runs behind (S-25.2 G-5).
FOLLOW_ON_IDEMPOTENCY_KEY: Final = "model-fit-follow-on:{job_id}"

# How the Jobs screen names what a job is about (S-25.2 G-6). A job type that
# names a strategy version gets the strategy, its ticker and the version
# number; a bar fetch gets the ticker and the span it covers. A type that
# names neither has no subject rather than a made-up one.
JOB_SUBJECT_VERSION: Final = "{strategy_name}, {symbol} v{version_number}"
JOB_SUBJECT_BAR_FETCH: Final = "{symbols} · {start_date} → {end_date}"
JOB_SUBJECT_CALENDAR: Final = "Trading calendar · {start_date} → {end_date}"
SUBJECT_SYMBOL_SEPARATOR: Final = ", "
PAYLOAD_FIELD_SYMBOL_IDS: Final = "symbol_ids"
# A fetch whose symbol has since been deleted still has to name something.
DELETED_SYMBOL_PLACEHOLDER: Final = "deleted symbol"
PAYLOAD_FIELD_START_DATE: Final = "start_date"
PAYLOAD_FIELD_END_DATE: Final = "end_date"

# What "clear finished" clears: the statuses a job never leaves.
JOB_STATUS_FILTER_TERMINAL: Final = "terminal"
