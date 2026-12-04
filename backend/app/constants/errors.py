"""Every error code and its message. No message literal appears at a
raise site: an exception class names its code here and the handler reads the
message from ERROR_MESSAGES."""

from __future__ import annotations

from typing import Final

ERR_VALIDATION: Final = "ERR_VALIDATION"
ERR_INTERNAL: Final = "ERR_INTERNAL"

ERR_UNKNOWN_SYMBOL: Final = "ERR_UNKNOWN_SYMBOL"
ERR_UNKNOWN_EXCHANGE: Final = "ERR_UNKNOWN_EXCHANGE"
ERR_INVALID_SYMBOL_FORMAT: Final = "ERR_INVALID_SYMBOL_FORMAT"
ERR_UNSUPPORTED_VENDOR: Final = "ERR_UNSUPPORTED_VENDOR"
ERR_UNKNOWN_VENDOR: Final = "ERR_UNKNOWN_VENDOR"
ERR_UNSUPPORTED_TIMEFRAME: Final = "ERR_UNSUPPORTED_TIMEFRAME"
ERR_SYMBOL_EXISTS: Final = "ERR_SYMBOL_EXISTS"
ERR_SYMBOL_IN_USE: Final = "ERR_SYMBOL_IN_USE"

ERR_UNKNOWN_COST_MODEL: Final = "ERR_UNKNOWN_COST_MODEL"
ERR_UNKNOWN_IMPACT_MODEL: Final = "ERR_UNKNOWN_IMPACT_MODEL"
ERR_UNKNOWN_POSITION_SIZER: Final = "ERR_UNKNOWN_POSITION_SIZER"
ERR_UNKNOWN_BENCHMARK_POLICY: Final = "ERR_UNKNOWN_BENCHMARK_POLICY"
ERR_UNKNOWN_METRIC: Final = "ERR_UNKNOWN_METRIC"
ERR_UNKNOWN_LABEL_BUILDER: Final = "ERR_UNKNOWN_LABEL_BUILDER"
ERR_UNKNOWN_STRATEGY_KIND: Final = "ERR_UNKNOWN_STRATEGY_KIND"
ERR_UNKNOWN_EXPORT_FORMAT: Final = "ERR_UNKNOWN_EXPORT_FORMAT"
ERR_UNKNOWN_LEARNER: Final = "ERR_UNKNOWN_LEARNER"
ERR_COST_MODEL_NOT_FOR_EXCHANGE: Final = "ERR_COST_MODEL_NOT_FOR_EXCHANGE"
ERR_UNKNOWN_RULE_OPERATOR: Final = "ERR_UNKNOWN_RULE_OPERATOR"
ERR_UNSORTABLE_METRIC: Final = "ERR_UNSORTABLE_METRIC"
ERR_REGISTRY_INCONSISTENT: Final = "ERR_REGISTRY_INCONSISTENT"
ERR_LEARNER_SERIALIZER_MISSING: Final = "ERR_LEARNER_SERIALIZER_MISSING"

ERR_PRICE_DOWNLOAD_FAILED: Final = "ERR_PRICE_DOWNLOAD_FAILED"
ERR_PRICE_RESPONSE_EMPTY: Final = "ERR_PRICE_RESPONSE_EMPTY"
ERR_CALENDAR_NOT_COVERED: Final = "ERR_CALENDAR_NOT_COVERED"
ERR_CALENDAR_RANGE: Final = "ERR_CALENDAR_RANGE"
ERR_INSUFFICIENT_HISTORY: Final = "ERR_INSUFFICIENT_HISTORY"
ERR_NO_BAR_DATA: Final = "ERR_NO_BAR_DATA"
ERR_UNKNOWN_VENDOR_SYMBOL: Final = "ERR_UNKNOWN_VENDOR_SYMBOL"

ERR_UNKNOWN_INDICATOR: Final = "ERR_UNKNOWN_INDICATOR"
ERR_UNKNOWN_INDICATOR_CONFIG: Final = "ERR_UNKNOWN_INDICATOR_CONFIG"
ERR_INDICATOR_CONFIG_IN_USE: Final = "ERR_INDICATOR_CONFIG_IN_USE"
ERR_INDICATOR_CONFIG_ACTIVE: Final = "ERR_INDICATOR_CONFIG_ACTIVE"
ERR_INDICATOR_CONFIG_MISMATCH: Final = "ERR_INDICATOR_CONFIG_MISMATCH"
ERR_DUPLICATE_PREVIEW_LAYER: Final = "ERR_DUPLICATE_PREVIEW_LAYER"
ERR_PARAMETER_OUT_OF_RANGE: Final = "ERR_PARAMETER_OUT_OF_RANGE"
ERR_UNKNOWN_PARAMETER: Final = "ERR_UNKNOWN_PARAMETER"
ERR_INSUFFICIENT_WARMUP: Final = "ERR_INSUFFICIENT_WARMUP"
ERR_INDICATOR_NAN: Final = "ERR_INDICATOR_NAN"

ERR_PERIOD_INVERTED: Final = "ERR_PERIOD_INVERTED"
ERR_PERIOD_NOT_TRADING_DAY: Final = "ERR_PERIOD_NOT_TRADING_DAY"
ERR_PERIOD_TOO_SHORT: Final = "ERR_PERIOD_TOO_SHORT"
ERR_WINDOW_OVERLAP: Final = "ERR_WINDOW_OVERLAP"
ERR_INSUFFICIENT_PURGE: Final = "ERR_INSUFFICIENT_PURGE"
ERR_VALIDATION_PERIOD_REQUIRED: Final = "ERR_VALIDATION_PERIOD_REQUIRED"
ERR_RANGE_NOT_APPLICABLE: Final = "ERR_RANGE_NOT_APPLICABLE"
ERR_PERIOD_NOT_APPLICABLE: Final = "ERR_PERIOD_NOT_APPLICABLE"
ERR_RANGE_REQUIRED: Final = "ERR_RANGE_REQUIRED"
ERR_ARTIFACT_NOT_ORPHAN: Final = "ERR_ARTIFACT_NOT_ORPHAN"
ERR_JOB_NOT_RETRYABLE: Final = "ERR_JOB_NOT_RETRYABLE"
ERR_JOB_ALREADY_LIVE: Final = "ERR_JOB_ALREADY_LIVE"
ERR_ARTIFACT_WRITE_IN_FLIGHT: Final = "ERR_ARTIFACT_WRITE_IN_FLIGHT"

ERR_UNKNOWN_SEARCH_METHOD: Final = "ERR_UNKNOWN_SEARCH_METHOD"
ERR_SEARCH_DEGENERATE: Final = "ERR_SEARCH_DEGENERATE"
ERR_CANDIDATE_GRID_INVALID: Final = "ERR_CANDIDATE_GRID_INVALID"
ERR_SEARCH_RUN_NOT_FOUND: Final = "ERR_SEARCH_RUN_NOT_FOUND"
ERR_AMBIGUOUS_FIT_SOURCE: Final = "ERR_AMBIGUOUS_FIT_SOURCE"
ERR_TRIAL_NOT_IN_SEARCH: Final = "ERR_TRIAL_NOT_IN_SEARCH"
ERR_SEARCH_RUN_VERSION_MISMATCH: Final = "ERR_SEARCH_RUN_VERSION_MISMATCH"

ERR_DEGENERATE_LABELS: Final = "ERR_DEGENERATE_LABELS"
# DegenerateDesignMatrixError gets its own code rather than reusing the label
# code, which means something else.
ERR_DEGENERATE_DESIGN_MATRIX: Final = "ERR_DEGENERATE_DESIGN_MATRIX"
ERR_DISCRETIZER_NOT_FITTED: Final = "ERR_DISCRETIZER_NOT_FITTED"
ERR_DISCRETIZER_REQUIRED: Final = "ERR_DISCRETIZER_REQUIRED"
ERR_STATE_OUT_OF_RANGE: Final = "ERR_STATE_OUT_OF_RANGE"
ERR_LEARNER_NOT_TRAINED: Final = "ERR_LEARNER_NOT_TRAINED"
ERR_FEATURE_MISMATCH: Final = "ERR_FEATURE_MISMATCH"

ERR_UNKNOWN_RULE_COLUMN: Final = "ERR_UNKNOWN_RULE_COLUMN"
ERR_RULE_TOO_DEEP: Final = "ERR_RULE_TOO_DEEP"
ERR_SHORT_NOT_ALLOWED: Final = "ERR_SHORT_NOT_ALLOWED"
ERR_INSUFFICIENT_CASH: Final = "ERR_INSUFFICIENT_CASH"
ERR_TRADE_PRICE_MISSING: Final = "ERR_TRADE_PRICE_MISSING"
ERR_NON_INTEGRAL_TRADE: Final = "ERR_NON_INTEGRAL_TRADE"
ERR_ZERO_POSITION_SIZE: Final = "ERR_ZERO_POSITION_SIZE"
ERR_INVALID_TRADE_SIZE: Final = "ERR_INVALID_TRADE_SIZE"
ERR_SERIES_TOO_SHORT: Final = "ERR_SERIES_TOO_SHORT"

ERR_STRATEGY_NOT_FOUND: Final = "ERR_STRATEGY_NOT_FOUND"
ERR_STRATEGY_VERSION_NOT_FOUND: Final = "ERR_STRATEGY_VERSION_NOT_FOUND"
ERR_RUN_NOT_FOUND: Final = "ERR_RUN_NOT_FOUND"
ERR_JOB_NOT_FOUND: Final = "ERR_JOB_NOT_FOUND"
ERR_STRATEGY_NAME_TAKEN: Final = "ERR_STRATEGY_NAME_TAKEN"
ERR_STRATEGY_ALREADY_ARCHIVED: Final = "ERR_STRATEGY_ALREADY_ARCHIVED"
ERR_TRAINING_NOT_APPLICABLE: Final = "ERR_TRAINING_NOT_APPLICABLE"
ERR_TRAINED_MODEL_MISSING: Final = "ERR_TRAINED_MODEL_MISSING"
ERR_MODEL_ARTIFACT_CORRUPT: Final = "ERR_MODEL_ARTIFACT_CORRUPT"
ERR_ARTIFACT_VERSION_UNSUPPORTED: Final = "ERR_ARTIFACT_VERSION_UNSUPPORTED"

ERR_JOB_NOT_CANCELLABLE: Final = "ERR_JOB_NOT_CANCELLABLE"
ERR_JOB_ABANDONED: Final = "ERR_JOB_ABANDONED"
ERR_TOO_MANY_RUNS: Final = "ERR_TOO_MANY_RUNS"
ERR_MIGRATION_PENDING: Final = "ERR_MIGRATION_PENDING"
ERR_DATABASE_UNAVAILABLE: Final = "ERR_DATABASE_UNAVAILABLE"

ERROR_MESSAGES: Final[dict[str, str]] = {
    ERR_VALIDATION: "The request body or query string is not valid.",
    ERR_INTERNAL: "The server failed to handle the request.",
    ERR_UNKNOWN_SYMBOL: "No symbol matches that identifier.",
    ERR_UNKNOWN_EXCHANGE: "No exchange adapter is registered for that exchange key.",
    ERR_INVALID_SYMBOL_FORMAT: "The symbol does not match the exchange's symbol format.",
    ERR_UNSUPPORTED_VENDOR: "The exchange cannot build a vendor symbol for that vendor.",
    ERR_UNKNOWN_VENDOR: "No price source is registered for that vendor key.",
    ERR_UNSUPPORTED_TIMEFRAME: "No bar repository is registered for that timeframe.",
    ERR_SYMBOL_EXISTS: "That symbol already exists on that exchange.",
    ERR_SYMBOL_IN_USE: "The symbol is referenced by a strategy and cannot be deleted.",
    ERR_UNKNOWN_COST_MODEL: "No cost model is registered for that key.",
    ERR_UNKNOWN_IMPACT_MODEL: "No impact model is registered for that key.",
    ERR_UNKNOWN_POSITION_SIZER: "No position sizer is registered for that key.",
    ERR_UNKNOWN_BENCHMARK_POLICY: "No benchmark policy is registered for that key.",
    ERR_UNKNOWN_METRIC: "No metric is registered for that key.",
    ERR_UNKNOWN_LABEL_BUILDER: "No label builder is registered for that key.",
    ERR_UNKNOWN_STRATEGY_KIND: "No strategy is registered for that kind.",
    ERR_UNKNOWN_EXPORT_FORMAT: "No exporter is registered for that format.",
    ERR_UNKNOWN_LEARNER: "No learner is registered for that key.",
    ERR_COST_MODEL_NOT_FOR_EXCHANGE: "That cost model is not registered for this exchange.",
    ERR_UNKNOWN_RULE_OPERATOR: "No condition operator is registered for that key.",
    ERR_UNSORTABLE_METRIC: "That metric has no sortable column.",
    ERR_REGISTRY_INCONSISTENT: "A stored plugin key has no registered implementation.",
    ERR_LEARNER_SERIALIZER_MISSING: "That learner family has no registered serializer.",
    ERR_PRICE_DOWNLOAD_FAILED: "The price vendor did not answer after every retry.",
    ERR_PRICE_RESPONSE_EMPTY: (
        "The price vendor returned no rows for a range that has trading days."
    ),
    ERR_CALENDAR_NOT_COVERED: "The stored trading calendar does not cover that date range.",
    ERR_CALENDAR_RANGE: "Shifting by trading days leaves the stored calendar.",
    ERR_INSUFFICIENT_HISTORY: (
        "The symbol has more leading empty rows than the listing lag allows."
    ),
    ERR_NO_BAR_DATA: "The symbol has no stored bar in that range.",
    ERR_UNKNOWN_VENDOR_SYMBOL: (
        "The vendor has no bars for that symbol, so it cannot be added to the universe."
    ),
    ERR_UNKNOWN_INDICATOR: "No indicator is registered for that key.",
    ERR_UNKNOWN_INDICATOR_CONFIG: "No indicator configuration matches that identifier.",
    ERR_INDICATOR_CONFIG_IN_USE: (
        "A strategy version is pinned to that indicator configuration, so it cannot be deleted."
    ),
    ERR_INDICATOR_CONFIG_ACTIVE: (
        "The active indicator configuration cannot be deleted. Save a new version first."
    ),
    ERR_INDICATOR_CONFIG_MISMATCH: (
        "That indicator configuration belongs to a different indicator."
    ),
    ERR_DUPLICATE_PREVIEW_LAYER: (
        "A preview names two configurations of the same indicator, which would "
        "draw two layers under one column name."
    ),
    ERR_PARAMETER_OUT_OF_RANGE: "The parameter value is outside its declared kind or bounds.",
    ERR_UNKNOWN_PARAMETER: "The owner declares no parameter with that name.",
    ERR_INSUFFICIENT_WARMUP: "The calendar cannot supply the warmup bars the indicators need.",
    ERR_INDICATOR_NAN: "A null value survived into the evaluation slice.",
    ERR_PERIOD_INVERTED: "A period's end date is not after its start date.",
    ERR_PERIOD_NOT_TRADING_DAY: "A period boundary falls on a date the exchange was not open.",
    ERR_PERIOD_TOO_SHORT: "A period holds fewer trading days than the minimum.",
    ERR_WINDOW_OVERLAP: "The evaluation window intersects another period.",
    ERR_INSUFFICIENT_PURGE: "Two periods are closer than the purge gap allows.",
    ERR_VALIDATION_PERIOD_REQUIRED: "This strategy version needs a validation period.",
    ERR_RANGE_NOT_APPLICABLE: (
        "This run takes its dates from the named periods, so a date range cannot be given."
    ),
    ERR_PERIOD_NOT_APPLICABLE: (
        "This strategy version has no such named period, so it can only be run over a date range."
    ),
    ERR_RANGE_REQUIRED: "This run needs a date range, and none was given.",
    ERR_JOB_NOT_RETRYABLE: "Only a failed job can be retried.",
    ERR_JOB_ALREADY_LIVE: (
        "Another job of that type is already queued or running under the same idempotency key."
    ),
    ERR_ARTIFACT_WRITE_IN_FLIGHT: (
        "A model fit is still running, so a file with no row yet may be one it is about to "
        "record. Wait for it to finish before deleting orphans."
    ),
    ERR_ARTIFACT_NOT_ORPHAN: (
        "A trained model still references that artifact, so only the reconciliation check "
        "may report it."
    ),
    ERR_UNKNOWN_SEARCH_METHOD: "No hyperparameter search is registered for that learner.",
    ERR_SEARCH_DEGENERATE: "No trial produced a finite objective value.",
    ERR_CANDIDATE_GRID_INVALID: (
        "The candidate values do not match what that search method varies."
    ),
    ERR_SEARCH_RUN_NOT_FOUND: "No hyperparameter search run matches that identifier.",
    ERR_AMBIGUOUS_FIT_SOURCE: (
        "Supply either a confirmed trial or explicit hyperparameters, not both."
    ),
    ERR_TRIAL_NOT_IN_SEARCH: "That trial does not belong to that search run.",
    ERR_SEARCH_RUN_VERSION_MISMATCH: "That search run belongs to another strategy version.",
    ERR_DEGENERATE_LABELS: "The training window produced too few rows or a missing label class.",
    ERR_DEGENERATE_DESIGN_MATRIX: (
        "The training rows are too few to solve for one coefficient per feature."
    ),
    ERR_DISCRETIZER_NOT_FITTED: "The discretizer was asked to transform before it was fitted.",
    ERR_DISCRETIZER_REQUIRED: "This learner needs a discretization configuration.",
    ERR_STATE_OUT_OF_RANGE: "A state index falls outside the learner's state space.",
    ERR_LEARNER_NOT_TRAINED: "The learner was queried before it was trained.",
    ERR_FEATURE_MISMATCH: "The evaluation feature columns differ from the trained set.",
    ERR_UNKNOWN_RULE_COLUMN: "A rule condition names a column the feature frame does not hold.",
    ERR_RULE_TOO_DEEP: "The rule tree is deeper than the maximum depth.",
    ERR_SHORT_NOT_ALLOWED: "This strategy version does not allow short positions.",
    ERR_INSUFFICIENT_CASH: "The trade would drive cash below zero.",
    ERR_TRADE_PRICE_MISSING: "A trade date has no price row.",
    ERR_NON_INTEGRAL_TRADE: "A share delta is not a whole number.",
    ERR_ZERO_POSITION_SIZE: "The position sizer returned zero shares for a non-zero position.",
    ERR_INVALID_TRADE_SIZE: "A trade reached the cost model with a non-positive share count.",
    ERR_SERIES_TOO_SHORT: "The series holds fewer than two bars.",
    ERR_STRATEGY_NOT_FOUND: "No strategy matches that identifier.",
    ERR_STRATEGY_VERSION_NOT_FOUND: "No strategy version matches that identifier.",
    ERR_RUN_NOT_FOUND: "No backtest run matches that identifier.",
    ERR_JOB_NOT_FOUND: "No job matches that identifier.",
    ERR_STRATEGY_NAME_TAKEN: "Another active strategy already uses that name.",
    ERR_STRATEGY_ALREADY_ARCHIVED: "That strategy is already archived.",
    ERR_TRAINING_NOT_APPLICABLE: "A manual strategy has nothing to train.",
    ERR_TRAINED_MODEL_MISSING: "The strategy version has no trained model.",
    ERR_MODEL_ARTIFACT_CORRUPT: "The model artifact does not match its recorded digest.",
    ERR_ARTIFACT_VERSION_UNSUPPORTED: "The artifact format version is newer than this build reads.",
    ERR_JOB_NOT_CANCELLABLE: "That job has already finished.",
    ERR_JOB_ABANDONED: "The job exhausted its attempts after a worker stopped reporting.",
    ERR_TOO_MANY_RUNS: "More runs were requested than the comparison limit allows.",
    ERR_MIGRATION_PENDING: "The database schema is behind the application's migration head.",
    ERR_DATABASE_UNAVAILABLE: "The database did not accept a connection.",
}

HTTP_STATUS_BAD_REQUEST: Final = 400
HTTP_STATUS_NOT_FOUND: Final = 404
HTTP_STATUS_CONFLICT: Final = 409
HTTP_STATUS_UNPROCESSABLE: Final = 422
HTTP_STATUS_INTERNAL: Final = 500
HTTP_STATUS_UNAVAILABLE: Final = 503

# The response status of each error, by code. A raise site may override it for
# the one group with two statuses - a registry key is 404 when it
# arrived as a path identifier and 422 when it arrived in a body or a query.
# Codes that only ever mark a job failed never reach a response; their status
# is what the handler would use if one were ever raised inside a request.
ERROR_HTTP_STATUS: Final[dict[str, int]] = {
    ERR_VALIDATION: HTTP_STATUS_UNPROCESSABLE,
    ERR_INTERNAL: HTTP_STATUS_INTERNAL,
    ERR_UNKNOWN_SYMBOL: HTTP_STATUS_NOT_FOUND,
    ERR_UNKNOWN_EXCHANGE: HTTP_STATUS_NOT_FOUND,
    ERR_INVALID_SYMBOL_FORMAT: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNSUPPORTED_VENDOR: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_VENDOR: HTTP_STATUS_NOT_FOUND,
    ERR_UNSUPPORTED_TIMEFRAME: HTTP_STATUS_UNPROCESSABLE,
    ERR_SYMBOL_EXISTS: HTTP_STATUS_CONFLICT,
    ERR_SYMBOL_IN_USE: HTTP_STATUS_CONFLICT,
    ERR_UNKNOWN_COST_MODEL: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_IMPACT_MODEL: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_POSITION_SIZER: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_BENCHMARK_POLICY: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_METRIC: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_LABEL_BUILDER: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_STRATEGY_KIND: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_EXPORT_FORMAT: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_LEARNER: HTTP_STATUS_UNPROCESSABLE,
    ERR_COST_MODEL_NOT_FOR_EXCHANGE: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_RULE_OPERATOR: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNSORTABLE_METRIC: HTTP_STATUS_UNPROCESSABLE,
    ERR_REGISTRY_INCONSISTENT: HTTP_STATUS_UNAVAILABLE,
    ERR_LEARNER_SERIALIZER_MISSING: HTTP_STATUS_INTERNAL,
    ERR_PRICE_DOWNLOAD_FAILED: HTTP_STATUS_INTERNAL,
    ERR_PRICE_RESPONSE_EMPTY: HTTP_STATUS_CONFLICT,
    ERR_CALENDAR_NOT_COVERED: HTTP_STATUS_CONFLICT,
    ERR_CALENDAR_RANGE: HTTP_STATUS_CONFLICT,
    ERR_INSUFFICIENT_HISTORY: HTTP_STATUS_CONFLICT,
    ERR_NO_BAR_DATA: HTTP_STATUS_NOT_FOUND,
    ERR_UNKNOWN_VENDOR_SYMBOL: HTTP_STATUS_NOT_FOUND,
    ERR_UNKNOWN_INDICATOR: HTTP_STATUS_NOT_FOUND,
    ERR_UNKNOWN_INDICATOR_CONFIG: HTTP_STATUS_NOT_FOUND,
    ERR_INDICATOR_CONFIG_IN_USE: HTTP_STATUS_CONFLICT,
    ERR_INDICATOR_CONFIG_ACTIVE: HTTP_STATUS_CONFLICT,
    ERR_INDICATOR_CONFIG_MISMATCH: HTTP_STATUS_UNPROCESSABLE,
    ERR_DUPLICATE_PREVIEW_LAYER: HTTP_STATUS_UNPROCESSABLE,
    ERR_PARAMETER_OUT_OF_RANGE: HTTP_STATUS_UNPROCESSABLE,
    ERR_UNKNOWN_PARAMETER: HTTP_STATUS_UNPROCESSABLE,
    ERR_INSUFFICIENT_WARMUP: HTTP_STATUS_CONFLICT,
    ERR_INDICATOR_NAN: HTTP_STATUS_INTERNAL,
    ERR_PERIOD_INVERTED: HTTP_STATUS_UNPROCESSABLE,
    ERR_PERIOD_NOT_TRADING_DAY: HTTP_STATUS_UNPROCESSABLE,
    ERR_PERIOD_TOO_SHORT: HTTP_STATUS_UNPROCESSABLE,
    ERR_WINDOW_OVERLAP: HTTP_STATUS_CONFLICT,
    ERR_INSUFFICIENT_PURGE: HTTP_STATUS_CONFLICT,
    ERR_VALIDATION_PERIOD_REQUIRED: HTTP_STATUS_UNPROCESSABLE,
    ERR_RANGE_NOT_APPLICABLE: HTTP_STATUS_UNPROCESSABLE,
    ERR_PERIOD_NOT_APPLICABLE: HTTP_STATUS_UNPROCESSABLE,
    ERR_RANGE_REQUIRED: HTTP_STATUS_UNPROCESSABLE,
    ERR_ARTIFACT_NOT_ORPHAN: HTTP_STATUS_CONFLICT,
    ERR_JOB_NOT_RETRYABLE: HTTP_STATUS_CONFLICT,
    ERR_JOB_ALREADY_LIVE: HTTP_STATUS_CONFLICT,
    ERR_ARTIFACT_WRITE_IN_FLIGHT: HTTP_STATUS_CONFLICT,
    ERR_UNKNOWN_SEARCH_METHOD: HTTP_STATUS_NOT_FOUND,
    ERR_SEARCH_DEGENERATE: HTTP_STATUS_INTERNAL,
    ERR_CANDIDATE_GRID_INVALID: HTTP_STATUS_UNPROCESSABLE,
    ERR_SEARCH_RUN_NOT_FOUND: HTTP_STATUS_NOT_FOUND,
    ERR_AMBIGUOUS_FIT_SOURCE: HTTP_STATUS_UNPROCESSABLE,
    ERR_TRIAL_NOT_IN_SEARCH: HTTP_STATUS_UNPROCESSABLE,
    ERR_SEARCH_RUN_VERSION_MISMATCH: HTTP_STATUS_UNPROCESSABLE,
    ERR_DEGENERATE_LABELS: HTTP_STATUS_CONFLICT,
    ERR_DEGENERATE_DESIGN_MATRIX: HTTP_STATUS_CONFLICT,
    ERR_DISCRETIZER_NOT_FITTED: HTTP_STATUS_INTERNAL,
    ERR_DISCRETIZER_REQUIRED: HTTP_STATUS_UNPROCESSABLE,
    ERR_STATE_OUT_OF_RANGE: HTTP_STATUS_INTERNAL,
    ERR_LEARNER_NOT_TRAINED: HTTP_STATUS_CONFLICT,
    ERR_FEATURE_MISMATCH: HTTP_STATUS_CONFLICT,
    ERR_UNKNOWN_RULE_COLUMN: HTTP_STATUS_UNPROCESSABLE,
    ERR_RULE_TOO_DEEP: HTTP_STATUS_UNPROCESSABLE,
    ERR_SHORT_NOT_ALLOWED: HTTP_STATUS_UNPROCESSABLE,
    ERR_INSUFFICIENT_CASH: HTTP_STATUS_CONFLICT,
    ERR_TRADE_PRICE_MISSING: HTTP_STATUS_INTERNAL,
    ERR_NON_INTEGRAL_TRADE: HTTP_STATUS_INTERNAL,
    ERR_ZERO_POSITION_SIZE: HTTP_STATUS_UNPROCESSABLE,
    ERR_INVALID_TRADE_SIZE: HTTP_STATUS_INTERNAL,
    ERR_SERIES_TOO_SHORT: HTTP_STATUS_UNPROCESSABLE,
    ERR_STRATEGY_NOT_FOUND: HTTP_STATUS_NOT_FOUND,
    ERR_STRATEGY_VERSION_NOT_FOUND: HTTP_STATUS_NOT_FOUND,
    ERR_RUN_NOT_FOUND: HTTP_STATUS_NOT_FOUND,
    ERR_JOB_NOT_FOUND: HTTP_STATUS_NOT_FOUND,
    ERR_STRATEGY_NAME_TAKEN: HTTP_STATUS_CONFLICT,
    ERR_STRATEGY_ALREADY_ARCHIVED: HTTP_STATUS_CONFLICT,
    ERR_TRAINING_NOT_APPLICABLE: HTTP_STATUS_CONFLICT,
    ERR_TRAINED_MODEL_MISSING: HTTP_STATUS_CONFLICT,
    ERR_MODEL_ARTIFACT_CORRUPT: HTTP_STATUS_INTERNAL,
    ERR_ARTIFACT_VERSION_UNSUPPORTED: HTTP_STATUS_CONFLICT,
    ERR_JOB_NOT_CANCELLABLE: HTTP_STATUS_CONFLICT,
    ERR_JOB_ABANDONED: HTTP_STATUS_INTERNAL,
    ERR_TOO_MANY_RUNS: HTTP_STATUS_UNPROCESSABLE,
    ERR_MIGRATION_PENDING: HTTP_STATUS_UNAVAILABLE,
    ERR_DATABASE_UNAVAILABLE: HTTP_STATUS_UNAVAILABLE,
}

# The keys an exception's details carry, and the values a period-boundary
# rejection puts under DETAIL_KEY_BOUND and DETAIL_KEY_REASON. They live here
# with the messages so that no raise site spells a details literal either.
DETAIL_KEY_BOUND: Final[str] = "bound"
DETAIL_KEY_DATE: Final[str] = "date"
DETAIL_KEY_EXCHANGE_KEY: Final[str] = "exchange_key"
DETAIL_KEY_REASON: Final[str] = "reason"
DETAIL_KEY_PERIOD: Final[str] = "period"
DETAIL_KEY_NEAREST_SESSION: Final[str] = "nearest_session"

PERIOD_BOUND_TRAINING_END: Final[str] = "training_end"
PERIOD_BOUND_VALIDATION_END: Final[str] = "validation_end"
PERIOD_BOUND_START_DATE: Final[str] = "start_date"
PERIOD_BOUND_END_DATE: Final[str] = "end_date"

# The date lies inside the requested range, but the exchange was closed on it.
PERIOD_BOUND_REASON_NOT_A_SESSION: Final[str] = "not_a_trading_session"
# The date lies before the first session or after the last session of the range.
PERIOD_BOUND_REASON_OUTSIDE_WINDOW: Final[str] = "outside_the_window"

# A purge gap is refused for one of two reasons, and the two are not the same
# fix: the window can be moved, the setting has to be raised.
PURGE_REASON_SHORTER_THAN_LABEL_HORIZON: Final[str] = "purge_shorter_than_label_horizon"
DETAIL_KEY_PURGE_TRADING_DAYS: Final[str] = "purge_trading_days"
DETAIL_KEY_LABEL_HORIZON_TRADING_DAYS: Final[str] = "label_horizon_trading_days"
DETAIL_KEY_FORWARD_DAYS: Final[str] = "forward_days"
DETAIL_KEY_EXECUTION_DELAY_DAYS: Final[str] = "execution_delay_days"

# A benchmark session the stored closes cannot price from prior data. Filling
# it from a later close would seed the comparison with the future.
BENCHMARK_REASON_NO_PRIOR_CLOSE: Final[str] = "no_close_on_or_before_session"
DETAIL_KEY_MISSING_SESSIONS: Final[str] = "missing_sessions"

# Calendar sessions before the vendor's first bar, trimmed rather than filled
# backward from a later price.
DETAIL_KEY_SYMBOL: Final[str] = "symbol"
DETAIL_KEY_LEADING_UNFILLABLE_ROWS: Final[str] = "leading_unfillable_rows"
DETAIL_KEY_MAX_LISTING_LAG_ROWS: Final[str] = "max_listing_lag_rows"
