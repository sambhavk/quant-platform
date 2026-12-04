"""Every HTTP path. A router names a constant here; no path literal
appears at a decorator, and the frontend's endpoints.ts mirrors this file."""

from __future__ import annotations

from typing import Final

from app.constants.simulation import PROMOTED_METRIC_KEYS

API_PREFIX: Final = "/api"

HEALTH: Final = "/health"

SYMBOLS: Final = "/symbols"
SYMBOL_BY_ID: Final = "/symbols/{symbol_id}"
SYMBOL_COVERAGE: Final = "/symbols/{symbol_id}/coverage"
# Resolution replaces creation: the locked UI has no add form, and two
# creators for one state is two ways to get it wrong.
SYMBOL_RESOLVE: Final = "/symbols/resolve"

MARKET_DATA_CALENDAR_SYNC: Final = "/market-data/calendar/sync"
MARKET_DATA_SYNC: Final = "/market-data/sync"
MARKET_DATA_BARS: Final = "/market-data/bars"
MARKET_DATA_PLAN: Final = "/market-data/plan"
# The split preview the Periods tab draws before any version exists.
MARKET_DATA_PERIODS: Final = "/market-data/periods"

CATALOG_PREFIX: Final = "/catalog"
CATALOG_EXCHANGES: Final = "/catalog/exchanges"
CATALOG_TIMEFRAMES: Final = "/catalog/timeframes"
CATALOG_VENDORS: Final = "/catalog/vendors"
CATALOG_INDICATORS: Final = "/catalog/indicators"
CATALOG_INDICATOR_PREVIEW: Final = "/catalog/indicators/preview"
CATALOG_LEARNERS: Final = "/catalog/learners"
CATALOG_LABEL_BUILDERS: Final = "/catalog/label-builders"
CATALOG_RULE_OPERATORS: Final = "/catalog/rule-operators"
CATALOG_COST_MODELS: Final = "/catalog/cost-models"
CATALOG_IMPACT_MODELS: Final = "/catalog/impact-models"
CATALOG_POSITION_SIZERS: Final = "/catalog/position-sizers"
CATALOG_BENCHMARK_POLICIES: Final = "/catalog/benchmark-policies"
CATALOG_METRICS: Final = "/catalog/metrics"
CATALOG_STRATEGY_KINDS: Final = "/catalog/strategy-kinds"
CATALOG_SEARCH_METHODS: Final = "/catalog/search-methods"

INDICATORS: Final = "/indicators"
INDICATOR_BY_KEY: Final = "/indicators/{indicator_key}"
INDICATOR_VERSIONS: Final = "/indicators/{indicator_key}/versions"
INDICATOR_VERSION_BY_NUMBER: Final = "/indicators/{indicator_key}/versions/{version_number}"
INDICATOR_STRATEGIES: Final = "/indicators/{indicator_key}/strategies"

STRATEGIES: Final = "/strategies"
STRATEGY_BY_ID: Final = "/strategies/{strategy_id}"
STRATEGY_VERSIONS: Final = "/strategies/{strategy_id}/versions"
STRATEGY_ARCHIVE: Final = "/strategies/{strategy_id}/archive"
STRATEGY_VERSION_SEARCH: Final = "/strategies/{strategy_id}/versions/{version_id}/search"
STRATEGY_VERSION_FIT: Final = "/strategies/{strategy_id}/versions/{version_id}/fit"
STRATEGY_VERSION_MODEL: Final = "/strategies/{strategy_id}/versions/{version_id}/model"
STRATEGY_VERSION_LABEL_PREVIEW: Final = (
    "/strategies/{strategy_id}/versions/{version_id}/label-preview"
)

SEARCHES: Final = "/searches"
SEARCH_BY_ID: Final = "/searches/{search_run_id}"

RUNS: Final = "/runs"
RUN_COMPARE: Final = "/runs/compare"
RUN_BY_ID: Final = "/runs/{run_id}"
RUN_EQUITY_CURVE: Final = "/runs/{run_id}/equity-curve"
RUN_TRADES: Final = "/runs/{run_id}/trades"
RUN_EXPORT: Final = "/runs/{run_id}/export"

JOBS: Final = "/jobs"
JOB_BY_ID: Final = "/jobs/{job_id}"
JOB_CANCEL: Final = "/jobs/{job_id}/cancel"
JOB_RETRY: Final = "/jobs/{job_id}/retry"

METRICS_SUMMARY: Final = "/metrics/summary"

DEFAULT_PAGE_LIMIT: Final = 50
MAXIMUM_PAGE_LIMIT: Final = 200
DEFAULT_PAGE_OFFSET: Final = 0

HTTP_STATUS_CREATED: Final = 201
HTTP_STATUS_ACCEPTED: Final = 202
HTTP_STATUS_NO_CONTENT: Final = 204

# The run list's sort vocabulary: `created_at` or any metric the
# schema promoted to a column. Anything else is ERR_UNSORTABLE_METRIC.
RUN_SORT_KEY_CREATED_AT: Final = "created_at"
SORTABLE_RUN_KEYS: Final[tuple[str, ...]] = (*PROMOTED_METRIC_KEYS, RUN_SORT_KEY_CREATED_AT)

# The System screen. The checkers behind these have integration
# tests and had no HTTP surface at all.
SYSTEM_ARTIFACTS: Final = "/system/artifacts"
SYSTEM_ARTIFACTS_CHECK: Final = "/system/artifacts/check"
SYSTEM_ARTIFACT_ORPHANS: Final = "/system/artifacts/orphans"
SYSTEM_REGISTRY_CONSISTENCY: Final = "/system/registry-consistency"
SYSTEM_BARS: Final = "/system/bars"
