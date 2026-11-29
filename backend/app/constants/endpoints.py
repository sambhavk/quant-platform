"""Every HTTP path (S-8). A router names a constant here; no path literal
appears at a decorator, and the frontend's endpoints.ts mirrors this file."""

from __future__ import annotations

from typing import Final

from app.constants.simulation import PROMOTED_METRIC_KEYS

API_PREFIX: Final = "/api"

HEALTH: Final = "/health"

SYMBOLS: Final = "/symbols"
SYMBOL_BY_ID: Final = "/symbols/{symbol_id}"
SYMBOL_COVERAGE: Final = "/symbols/{symbol_id}/coverage"

MARKET_DATA_CALENDAR_SYNC: Final = "/market-data/calendar/sync"
MARKET_DATA_SYNC: Final = "/market-data/sync"
MARKET_DATA_BARS: Final = "/market-data/bars"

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

STRATEGIES: Final = "/strategies"
STRATEGY_BY_ID: Final = "/strategies/{strategy_id}"
STRATEGY_VERSIONS: Final = "/strategies/{strategy_id}/versions"
STRATEGY_ARCHIVE: Final = "/strategies/{strategy_id}/archive"
STRATEGY_VERSION_SEARCH: Final = "/strategies/{strategy_id}/versions/{version_id}/search"
STRATEGY_VERSION_FIT: Final = "/strategies/{strategy_id}/versions/{version_id}/fit"
STRATEGY_VERSION_MODEL: Final = "/strategies/{strategy_id}/versions/{version_id}/model"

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

METRICS_SUMMARY: Final = "/metrics/summary"

DEFAULT_PAGE_LIMIT: Final = 50
MAXIMUM_PAGE_LIMIT: Final = 200
DEFAULT_PAGE_OFFSET: Final = 0

HTTP_STATUS_CREATED: Final = 201
HTTP_STATUS_ACCEPTED: Final = 202
HTTP_STATUS_NO_CONTENT: Final = 204

# The run list's sort vocabulary (S-8.6): `created_at` or any metric the
# schema promoted to a column. Anything else is ERR_UNSORTABLE_METRIC.
RUN_SORT_KEY_CREATED_AT: Final = "created_at"
SORTABLE_RUN_KEYS: Final[tuple[str, ...]] = (*PROMOTED_METRIC_KEYS, RUN_SORT_KEY_CREATED_AT)
