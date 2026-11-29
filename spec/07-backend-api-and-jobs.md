# 07 — Backend: Jobs, API Layer and Frontend Component Contract

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

### S-6.18 Job queue and worker

- Serves: R-12.
- Purpose: run data sync, training and backtests off the request path, with visible state.
- Public interface:
  - `app.repositories.job_repository.JobRepository` (ABC): `enqueue(self, job_type: JobType, payload: dict, idempotency_key: str | None) -> JobRecord`; `claim_next(self, worker_id: str, job_types: tuple[JobType, ...]) -> JobRecord | None`; `update_progress(self, job_id: int, progress: float) -> None`; `mark_succeeded(self, job_id: int, result: dict) -> None`; `mark_failed(self, job_id: int, error_code: str, error_message: str) -> None`; `request_cancel(self, job_id: int) -> None`; `is_cancel_requested(self, job_id: int) -> bool`; `release_stale(self, heartbeat_timeout_seconds: int) -> int`.
  - `claim_next` runs `UPDATE jobs SET status='running', ... WHERE id = (SELECT id FROM jobs WHERE status='queued' AND job_type = ANY(:types) ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING ...`.
  - `app.services.job_worker.JobWorker(job_repository, handlers: Mapping[JobType, JobHandler], poll_interval_seconds: float, heartbeat_interval_seconds: float, job_timeout_seconds: int, worker_id: str)` — `run_forever(self) -> None`, `run_once(self) -> bool`.
  - `app.services.job_handler.JobHandler` (ABC): `job_type: str`; `payload_model: type[pydantic.BaseModel]`; `execute(self, payload: dict, progress: ProgressReporter) -> dict`. `app.services.job_handler_registry.JobHandlerRegistry` maps `job_type` to the handler, so the worker holds no `if job_type == ...` chain and a new job type (a paper-trading session, a walk-forward sweep, a report build) is one new handler file plus one registration line and one `CHECK` value in a migration (S-24.17). Phase 1 implementations: `MarketDataSyncJobHandler`, `HyperparameterSearchJobHandler`, `ModelFitJobHandler`, `BacktestJobHandler`. The search and the fit are separate job types because a human decision sits between them (D-15).
  - `app.services.progress_reporter.ProgressReporter(job_repository, job_id, throttle_seconds: float)` — `report(self, fraction: float) -> None`, `raise_if_cancelled(self) -> None` raising `JobCancelledError`.
- Behavior: `run_once` claims one job, runs its handler inside a timeout, writes a heartbeat every `heartbeat_interval_seconds`, and on return marks the job succeeded with the handler's result dict. A `DomainError` is recorded as failed with its `error_code`; any other exception is recorded as failed with `ERR_INTERNAL` and the traceback at `ERROR` level. `JobCancelledError` records `cancelled`. `release_stale` returns jobs whose heartbeat is older than `heartbeat_timeout_seconds` to `queued`, incrementing `attempt_count`, and marks them failed with `ERR_JOB_ABANDONED` once `attempt_count` exceeds `MAX_JOB_ATTEMPTS`. `enqueue` with a non-null `idempotency_key` that matches a `queued` or `running` row returns that row instead of inserting.
- Errors: `JobCancelledError`, `JobNotFoundError` (`ERR_JOB_NOT_FOUND`), `JobNotCancellableError` (`ERR_JOB_NOT_CANCELLABLE`).
- Test profile: Python microservice — integration level against a real Postgres, including two concurrent workers claiming from a 10-job queue and asserting no job runs twice.

### S-6.19 API routers

- Serves: R-1, R-2, R-4, R-5, R-6, R-7, R-8, R-9, R-12, R-14, R-17.
- Purpose: HTTP surface; parse, validate, delegate. No business logic, no queries.
- Public interface: the endpoints of S-8, one router module per resource — `routers/health_router.py`, `symbols_router.py`, `market_data_router.py`, `catalog_router.py`, `strategies_router.py`, `searches_router.py`, `runs_router.py`, `jobs_router.py`, `metrics_router.py`. `catalog_router.py` serves every registry of S-24 through one generic `CatalogSerializer`, so exposing a new registry is one registration line rather than a new endpoint. Each depends on services through `fastapi.Depends` providers in `app/dependencies.py`.
- Behavior: every request body is a Pydantic v2 model with `model_config = ConfigDict(extra="forbid")`; every response is a Pydantic model; every list endpoint takes `limit` (default 50, maximum 200) and `offset`.
- Errors: all domain errors map to HTTP through the one handler of S-10.1.
- Test profile: Python microservice — API contract level through the `httpx` test client against a real database.

### S-6.20 Frontend application

- Serves: R-1, R-4, R-5, R-6, R-7, R-8, R-12, R-14, R-17.
- Purpose: the operator surface described in S-12.
- Public interface: pages `pages/data-page.tsx`, `pages/strategies-page.tsx`, `pages/strategy-builder-page.tsx`, `pages/runs-page.tsx`, `pages/run-detail-page.tsx`, `pages/comparison-page.tsx`; services `services/market-data-service.ts`, `catalog-service.ts`, `strategy-service.ts`, `run-service.ts`, `job-service.ts`; hooks `use-symbol-universe.ts`, `use-indicator-catalog.ts`, `use-learner-catalog.ts`, `use-strategy-draft.ts`, `use-job-status.ts`, `use-run-comparison.ts`.
- Behavior: every dropdown whose members are platform entities — exchange, timeframe, indicator, learner, label builder, rule operator, cost model, impact model, position sizer, benchmark policy, metric — is populated from `GET /api/catalog/*` and rendered by one generic `catalog-select.tsx` plus `parameter-control.tsx`. No entity key, label, default or bound is written in the frontend, so a backend-side addition appears in the UI with no frontend change (R-18, AC-ext-5). TypeScript strict; React 19 + Vite; TanStack Query for all server state with `use-job-status` polling `GET /api/jobs/{id}` every `JOB_POLL_INTERVAL_MS` while the job is `queued` or `running`; Recharts for the equity curve and drawdown charts; all endpoint paths from `constants/endpoints.ts`, all user-facing strings from `constants/copy.ts`. Parameter controls are generated from the catalog response, never hardcoded.
- Errors: every data-driven component renders explicit loading, empty and error states; the error state shows the backend `error_code` and `message`.
- Test profile: React frontend — component level (Vitest + Testing Library) with the API mocked at the service layer, end-to-end (Playwright) against a running backend for the two flows of S-9.2 and S-9.3.

---

## S-8 API contracts

Serves: R-1, R-2, R-4, R-5, R-6, R-7, R-8, R-9, R-11, R-12, R-14, R-17.

Base path `/api`. No authentication (R-1). All paths are constants in `app/constants/endpoints.py` and `frontend/src/constants/endpoints.ts`.

### S-8.1 Conventions, validation and errors

- Every request body and query model is a Pydantic v2 `BaseModel` with `model_config = ConfigDict(extra="forbid")`: **unknown keys are rejected** with `422` and `ERR_VALIDATION`, listing each offending key.
- Empty input handling, uniformly: a missing required field → `422 ERR_VALIDATION`; an explicit `null` in a non-nullable field → `422 ERR_VALIDATION`; an empty string in a required `str` → `422 ERR_VALIDATION` (every required string field carries `min_length=1`); an empty list where at least one element is required → `422 ERR_VALIDATION` (`min_length=1` on the field).
- Error response schema, from `app/models/api/error_response.py`:
  ```json
  {"error_code": "ERR_WINDOW_OVERLAP",
   "message": "Backtest window overlaps the training window",
   "details": {"boundary": "validation->test", "validation_end": "2023-12-29", "test_start": "2024-01-02", "required_trading_days": 10, "actual_trading_days": 1}}
  ```
- Status codes: `200` read, `201` create, `202` accepted (job enqueued), `204` delete, `404` not found, `409` conflict, `422` validation, `503` dependency unavailable, `500` unexpected.
- Idempotency: `POST /api/market-data/sync`, `POST /api/strategies/{id}/versions/{version_id}/search`, `POST /api/strategies/{id}/versions/{version_id}/fit` and `POST /api/runs` accept an optional `idempotency_key`; a repeated key while a matching job is `queued` or `running` returns `202` with the existing `job_id` rather than a second job.
- Pagination: `limit` (default 50, maximum 200, `422` above the maximum) and `offset` (default 0) on every collection; responses carry `{"items": [...], "total": <int>, "limit": <int>, "offset": <int>}`.

### S-8.2 Symbols and market data

| Method and path | Request | Response | Codes |
|---|---|---|---|
| `GET /api/symbols` | `limit`, `offset`, `is_active`, `search` | `Page[SymbolResponse]` | 200, 422 |
| `POST /api/symbols` | `SymbolCreateRequest(symbol, exchange_key="NSE", vendor_key="yfinance", vendor_symbol=None, name=None, instrument_kind="equity", listed_on=None)` — a null `vendor_symbol` is derived by `ExchangeAdapter.to_vendor_symbol` | `SymbolResponse` | 201, 404 `ERR_UNKNOWN_EXCHANGE`, 409 `ERR_SYMBOL_EXISTS`, 422 `ERR_INVALID_SYMBOL_FORMAT` |
| `DELETE /api/symbols/{symbol_id}` | — | — | 204, 404 `ERR_UNKNOWN_SYMBOL`, 409 `ERR_SYMBOL_IN_USE` |
| `GET /api/symbols/{symbol_id}/coverage` | — | `BarCoverageResponse(first_date, last_date, bar_count, missing_trading_days)` | 200, 404 |
| `POST /api/market-data/calendar/sync` | `CalendarSyncRequest(start_date, end_date)` | `JobAcceptedResponse(job_id)` | 202, 422 |
| `POST /api/market-data/sync` | `MarketDataSyncRequest(symbol_ids: list[int] (min_length=1), start_date, end_date, idempotency_key=None)` | `JobAcceptedResponse` | 202, 404 `ERR_UNKNOWN_SYMBOL`, 422 |
| `GET /api/market-data/bars` | `symbol`, `start_date`, `end_date`, `columns` | `BarSeriesResponse(symbol, dates, columns: dict[str, list[float]])` | 200, 404 `ERR_NO_BAR_DATA`, 422 |

Example: `POST /api/symbols` with `{"symbol":"RELIANCE","vendor_symbol":"RELIANCE.NS"}` → `201 {"id":1,"symbol":"RELIANCE","vendor_symbol":"RELIANCE.NS","exchange":"NSE","instrument_kind":"equity","is_active":true}`.

### S-8.3 Catalogs

Every registry of S-24 is exposed by one generic catalog router, so the UI never hardcodes an entity and a new implementation appears automatically (R-18, AC-ext-5):

| Path | Registry | Extra fields per entry |
|---|---|---|
| `GET /api/catalog/exchanges` | `ExchangeRegistry` | `currency_code`, `timezone_name`, `trading_days_per_year`, `benchmark_symbol`, `supported_timeframes`, `default_cost_model_key`, `allows_delivery_short` |
| `GET /api/catalog/timeframes` | `Timeframe` | `bars_per_year` |
| `GET /api/catalog/vendors` | `PriceSourceRegistry` | `supported_timeframes` |
| `GET /api/catalog/indicators` | `IndicatorRegistry` | `output_name` |
| `GET /api/catalog/learners` | `LearnerRegistry` | `requires_discretized_features`, `label_kind` |
| `GET /api/catalog/label-builders` | `LabelBuilderRegistry` | `label_kind` |
| `GET /api/catalog/rule-operators` | `ConditionOperatorRegistry` | — |
| `GET /api/catalog/cost-models` | `CostModelRegistry` | `exchange_keys`; takes `?exchange=NSE` |
| `GET /api/catalog/impact-models` | `ImpactModelRegistry` | — |
| `GET /api/catalog/position-sizers` | `PositionSizerRegistry` | — |
| `GET /api/catalog/benchmark-policies` | `BenchmarkPolicyRegistry` | — |
| `GET /api/catalog/metrics` | `MetricRegistry` | `higher_is_better` |
| `GET /api/catalog/strategy-kinds` | `StrategyKindRegistry` | `requires_training` |
| `GET /api/catalog/search-methods` | `HyperparameterSearchRegistry` | `learner_key`, `repeat_count`, `searched_hyperparameters`, `candidate_count` |

Every response is `Page[CatalogEntryResponse]` where `CatalogEntryResponse(key, label, parameters: list[ParameterSpecResponse], extra: dict[str, object])`, serialized by `app/services/catalog_serializer.py` from the registry's `ParameterSpec` tuples. An unregistered key on any path returns `404` with the owning registry's error code.

#### Indicator catalog

`GET /api/catalog/indicators` → `200`

```json
{"items":[{"key":"bollinger_percent_b","label":"Bollinger %B","output_name":"bollinger",
  "parameters":[
    {"name":"window","label":"Window","kind":"int","default":20,"minimum":2,"maximum":250,
     "allowed_values":null},
    {"name":"num_std","label":"Std devs","kind":"float","default":2.0,"minimum":0.5,"maximum":5.0,
     "allowed_values":null}]}],
 "total":7,"limit":50,"offset":0}
```

`POST /api/catalog/indicators/preview` with `IndicatorPreviewRequest(symbol, start_date, end_date, specs: list[ResolvedIndicatorSpecRequest] (min_length=1))` → `200 IndicatorFrameResponse(dates, columns)`; `422 ERR_PARAMETER_OUT_OF_RANGE`; `409 ERR_INSUFFICIENT_WARMUP`.

#### Learner catalog

`GET /api/catalog/learners` → `200` with the same shape plus `requires_discretized_features` and `label_kind` per entry. Example entry: `{"key":"random_forest","label":"Random forest","requires_discretized_features":false,"label_kind":"class","parameters":[{"name":"leaf_size","kind":"int","default":5,"minimum":1,"maximum":500},{"name":"bags","kind":"int","default":50,"minimum":1,"maximum":500}]}`.

### S-8.4 Reserved

Merged into S-8.3 when the catalogs were unified; the ID is retained rather than reused so earlier references stay valid.

### S-8.5 Strategies and versions

| Method and path | Request | Response | Codes |
|---|---|---|---|
| `GET /api/strategies` | `limit`, `offset`, `kind`, `include_archived` | `Page[StrategyResponse]` | 200, 422 |
| `POST /api/strategies` | `StrategyCreateRequest(name, description, kind, symbol_id, config: ManualRuleConfigRequest | MLStrategyConfigRequest, parameter_choices, training_start, training_end, allow_short, seed)` | `StrategyResponse` with `current_version` | 201, 409 `ERR_STRATEGY_NAME_TAKEN`, 422 |
| `GET /api/strategies/{id}` | — | `StrategyDetailResponse` | 200, 404 `ERR_STRATEGY_NOT_FOUND` |
| `POST /api/strategies/{id}/versions` | same body as create, minus `name` and `kind` | `StrategyVersionResponse` | 201, 404, 422 |
| `GET /api/strategies/{id}/versions` | `limit`, `offset` | `Page[StrategyVersionResponse]` | 200, 404 |
| `POST /api/strategies/{id}/archive` | — | `StrategyResponse` | 200, 404, 409 `ERR_STRATEGY_ALREADY_ARCHIVED` |
| `POST /api/strategies/{id}/versions/{version_id}/search` | `SearchRequest(objective_key=None, idempotency_key=None)` | `JobAcceptedResponse` carrying `job_type` so the client knows whether a search or a direct fit was started | 202, 404 `ERR_STRATEGY_VERSION_NOT_FOUND`, 409 `ERR_TRAINING_NOT_APPLICABLE` (manual strategy), 422 `ERR_VALIDATION_PERIOD_REQUIRED` |
| `POST /api/strategies/{id}/versions/{version_id}/fit` | `ModelFitRequest` of S-6.24 | `JobAcceptedResponse` | 202, 404 `ERR_STRATEGY_VERSION_NOT_FOUND` / `ERR_SEARCH_RUN_NOT_FOUND`, 409 `ERR_TRAINING_NOT_APPLICABLE`, 422 `ERR_AMBIGUOUS_FIT_SOURCE` / `ERR_TRIAL_NOT_IN_SEARCH` / `ERR_SEARCH_RUN_VERSION_MISMATCH` / `ERR_PARAMETER_OUT_OF_RANGE` |
| `GET /api/strategies/{id}/versions/{version_id}/model` | — | `TrainedModelResponse` | 200, 404 `ERR_TRAINED_MODEL_MISSING` |

`parameter_choices` shape, the R-6 surface:

```json
{"indicators": {"bollinger_percent_b": {"window": {"mode":"manual","value":25},
    "num_std": {"mode":"manual","value":2.0}}},
 "learner": {"leaf_size": {"mode":"manual","value":5}}}
```

`mode` accepts only `"manual"` (S-6.8), so a body carrying `"auto"` is rejected with `422 ERR_VALIDATION` naming `parameter_choices.<owner>.<parameter>.mode`; objective-based resolution is deferred (D-6). An omitted parameter is resolved from its catalog default, and `bags` above demonstrates that: it is absent from the request and appears in the response's `resolved_parameters` with provenance `default`. Resolution is pure and in-memory, so `POST /api/strategies` is synchronous and returns `201` with the created version; no job is enqueued.

### S-8.6 Runs

| Method and path | Request | Response | Codes |
|---|---|---|---|
| `POST /api/runs` | `BacktestRequest` of S-6.16 plus `idempotency_key`; the test window is in the body, the training and validation windows come from the strategy version (R-19) | `JobAcceptedResponse` | 202, 404, 409 `ERR_WINDOW_OVERLAP` / `ERR_INSUFFICIENT_PURGE` / `ERR_TRAINED_MODEL_MISSING`, 422 `ERR_PERIOD_INVERTED` / `ERR_PERIOD_NOT_TRADING_DAY` / `ERR_PERIOD_TOO_SHORT` |
| `GET /api/runs` | `limit`, `offset`, `strategy_id`, `period` (`training`, `validation` or `test`), `order_by` (`created_at` or any `MetricRegistry` key that is a promoted column) | `Page[RunSummaryResponse]` | 200, 422 `ERR_UNSORTABLE_METRIC` |
| `GET /api/runs/{run_id}` | — | `RunDetailResponse(metrics, benchmark_metrics, cost_model_config, trade_count)` | 200, 404 `ERR_RUN_NOT_FOUND` |
| `GET /api/runs/{run_id}/equity-curve` | — | `EquityCurveResponse(dates, portfolio_value, benchmark_value, drawdown)` | 200, 404 |
| `GET /api/runs/{run_id}/trades` | `limit`, `offset` | `Page[TradeResponse]` | 200, 404, 422 |
| `GET /api/runs/compare` | `run_ids` (repeated, 2–`MAX_COMPARISON_RUNS=6`) | `RunComparisonResponse(runs, aligned_dates, series)` | 200, 404, 422 `ERR_TOO_MANY_RUNS` |
| `GET /api/runs/{run_id}/export` | `dataset` (`equity_curve`, `trades`, `metrics`), `format` (a `ResultExporterRegistry` key, default `csv`) | the exporter's media type, `Content-Disposition: attachment` | 200, 404, 422 `ERR_UNKNOWN_EXPORT_FORMAT` |

### S-8.7 Jobs

| Method and path | Request | Response | Codes |
|---|---|---|---|
| `GET /api/jobs` | `limit`, `offset`, `status`, `job_type` | `Page[JobResponse]` | 200, 422 |
| `GET /api/jobs/{job_id}` | — | `JobResponse(id, job_type, status, progress, error_code, error_message, result, started_at, finished_at)` | 200, 404 `ERR_JOB_NOT_FOUND` |
| `POST /api/jobs/{job_id}/cancel` | — | `JobResponse` | 200, 404, 409 `ERR_JOB_NOT_CANCELLABLE` |

`GET /health` (outside `/api`) → `200 {"status":"ok","database":"ok","alembic_head":"0005_validation_period_and_search"}` or `503` with `ERR_MIGRATION_PENDING` / `ERR_DATABASE_UNAVAILABLE`.

---

### S-8.8 Hyperparameter searches

Serves R-20, R-21.

| Method and path | Request | Response | Codes |
|---|---|---|---|
| `GET /api/searches` | `limit`, `offset`, `strategy_version_id` | `Page[SearchRunSummaryResponse(id, learner_key, search_key, objective_key, candidate_count, abandoned_early, recommended_trial_id, created_at)]` | 200, 422 |
| `GET /api/searches/{search_run_id}` | — | `SearchRunDetailResponse` | 200, 404 `ERR_SEARCH_RUN_NOT_FOUND` |

`SearchRunDetailResponse` carries the run's fields plus `trials`, every trial ordered by `rank` with nulls last:

```json
{"id":11,"strategy_version_id":4,"learner_key":"random_forest",
 "search_key":"leaf_size_bag_count_grid","objective_key":"sharpe_ratio",
 "training_start":"2015-01-01","training_end":"2021-12-31",
 "validation_start":"2022-01-17","validation_end":"2023-12-29",
 "repeat_count":5,"candidate_count":15,"abandoned_early":false,
 "standard_error_multiple":3.0,"recommended_trial_id":97,
 "trials":[
   {"id":97,"hyperparameters":{"leaf_size":12,"bags":30},
    "objective_mean":0.912,"objective_standard_error":0.041,
    "objective_values":[0.88,0.95,0.90,0.93,0.90],
    "epochs_used":null,"is_within_band":true,"is_recommended":true,
    "rank":1,"fit_seconds":18.402},
   {"id":98,"hyperparameters":{"leaf_size":20,"bags":30},
    "objective_mean":0.871,"objective_standard_error":0.052,
    "objective_values":[0.80,0.92,0.85,0.90,0.89],
    "epochs_used":null,"is_within_band":true,"is_recommended":false,
    "rank":2,"fit_seconds":17.980}]}
```

`objective_values` is returned in full rather than summarized, because the standard error that decides the band is only auditable from the individual scores. A trial whose every repeat raised is returned with `objective_mean`, `objective_standard_error` and `rank` all null, so the client shows it as attempted-and-failed rather than dropping it.

Confirming a trial is not a `PATCH` on the search: the search run is an immutable record of a measurement, and a confirmation creates a model. It is `POST .../fit` with `search_run_id` and `trial_id` (S-8.5), which is also what makes an override indistinguishable in shape from accepting the recommendation — only `selection_mode` on the resulting `trained_models` row differs.

## S-9 State and sequences

Serves: R-12, R-9.

### S-9.1 Job state machine

```
            enqueue
              │
              ▼
  ┌───────> queued ───────────────┐ cancel (cancel_requested=true, immediate)
  │           │ claim_next        ▼
  │           ▼                cancelled
  │        running ──── execute raises JobCancelledError ──> cancelled
  │           │
  │           ├── execute returns ─────────> succeeded
  │           ├── execute raises DomainError ──> failed (error_code = domain code)
  │           ├── execute raises other ──────> failed (ERR_INTERNAL)
  │           └── heartbeat older than HEARTBEAT_TIMEOUT_SECONDS
  └── release_stale, attempt_count += 1  (→ failed ERR_JOB_ABANDONED once attempt_count > MAX_JOB_ATTEMPTS)
```

| Transition | Guard |
|---|---|
| `queued` → `running` | a worker claims it with `FOR UPDATE SKIP LOCKED`; sets `worker_id`, `started_at`, `heartbeat_at` |
| `queued` → `cancelled` | `POST /api/jobs/{id}/cancel`; sets `finished_at` |
| `running` → `cancelled` | `cancel_requested` is true at the next `progress.raise_if_cancelled()` checkpoint |
| `running` → `succeeded` / `failed` | handler returned or raised; sets `finished_at` |
| `running` → `queued` | `release_stale` and `attempt_count <= MAX_JOB_ATTEMPTS` |
| any terminal → anything | forbidden; `request_cancel` on a terminal job raises `JobNotCancellableError` |

### S-9.2 Sequence — data ingest

```
UI → POST /api/market-data/sync            → 202 {job_id}
UI → GET  /api/jobs/{job_id}  (poll)       → running, progress 0.4
Worker: claim → MarketDataSyncJobHandler
        TradingCalendarService.assert_covers
        for each symbol: PriceSourceRepository.fetch_daily_bars
                         reindex to trading days, ffill, bfill
                         BarRepository.upsert_bars
                         progress.report((i+1)/n); progress.raise_if_cancelled()
        insert data_sync_runs row per symbol
        mark_succeeded({"symbols": [...SymbolSyncResult...]})
UI → GET  /api/jobs/{job_id}               → succeeded, result
```

Failure flow: `fetch_daily_bars` exhausts retries → `PriceDownloadError` → job `failed` with `ERR_PRICE_DOWNLOAD_FAILED`; already-upserted symbols stay committed (per-symbol transaction), and the `data_sync_runs` row for the failing symbol records `status='failed'` with the error code, so a re-run resumes rather than restarting.

### S-9.3 Sequence — ML strategy: create, train, backtest

```
UI → POST /api/strategies (kind="ml", parameter_choices all mode="manual" or omitted)
API: ParameterResolver.resolve  (pure, in-memory: manual values validated, the rest defaulted)
     insert strategies + strategy_versions (config, resolved_parameters, seed)
       → 201 {strategy_id, current_version: {id, …, resolved_parameters}}

UI → POST /api/strategies/{id}/versions/{vid}/search → 202 {job_id, job_type}
       (the search-then-confirm-then-fit flow is S-9.5)

UI → POST /api/runs {strategy_version_id, test_start, test_end, seed}
       → 202 {job_id}
Worker: BacktestOrchestrator.run
          WindowValidator.validate (overlap, purge)
          per period: indicator frame → MLStrategy.target_positions
                      TradeBuilder.build (shift by 1 bar)
                      PortfolioSimulator.simulate (cost model, cash and short guards)
                      MetricsService.compute
                      BenchmarkService.simulate_benchmark + MetricsService.compute
                      persist backtest_runs + equity points + trades
        mark_succeeded({"run_group_id":…, "run_ids":[…]})
UI → GET /api/runs/{run_id}, /equity-curve, /trades
```

Failure flows: `WindowValidator` raises before any compute, so no partial run rows exist; a `PortfolioSimulator` rejection (`ERR_INSUFFICIENT_CASH`, `ERR_SHORT_NOT_ALLOWED`) aborts the period and the job fails without persisting that period; a failure in a later period leaves the earlier periods' committed rows and the job records the error, because `ORDERED_PERIODS` runs `training`, `validation`, `test` in that order and an earlier period's result stays valid on its own.

### S-9.5 Sequence — hyperparameter search, confirmation, model fit

Serves R-20, R-21. One Train action in the UI, two jobs, one human decision between them (D-15).

```
UI → POST /api/strategies/{id}/versions/{vid}/search → 202 {job_id, job_type:"hyperparameter_search"}
Worker: HyperparameterSearchService.run
          load version; require validation_start  (else ERR_VALIDATION_PERIOD_REQUIRED)
          search = HyperparameterSearchRegistry.get(version.learner_key)
          frames = TrainingDataBuilder.build(version, training_start..training_end,
                                             fit_discretizer=True)        ← ONCE
          insert hyperparameter_search_runs (recommended_trial_id = NULL)
          for candidate in search.enumerate_candidates():
              for repeat in range(search.repeat_count):
                  learner = LearnerRegistry.get(key).factory(
                                **candidate, random_state=Generator(derived_seed))
                  learner.add_evidence(frames)
                  score = ValidationScorer.score(learner, version, periods)
              insert hyperparameter_search_trials row (values, mean, standard error)
              progress.report(done / estimated); check cancel
              if search.should_abandon(observed): break
          compute band vs best; rank; search.recommend(trials)
          update the run's recommended_trial_id        ← all in one transaction
        mark_succeeded({"search_run_id": …, "recommended_trial_id": …})

UI → GET /api/searches/{search_run_id}       → trial table, recommendation preselected
     ──────────────── the user confirms or overrides ────────────────
UI → POST /api/strategies/{id}/versions/{vid}/fit {search_run_id, trial_id}
       → 202 {job_id, job_type:"model_fit"}
Worker: ModelFitService.fit_confirmed
          validate exactly one hyperparameter source; trial belongs to run;
            run belongs to this version
          frames = TrainingDataBuilder.build(version,
                     training_start..validation_end, fit_discretizer=True)
          learner.add_evidence(frames)                 ← refit on TRAIN + VAL (D-16)
          FileSystemModelArtifactRepository.save → sha256
          insert trained_models (search_run_id, selected_trial_id,
                                 selection_mode, fitted_on='training_and_validation')
          supersede the previous active artifact
        mark_succeeded({"trained_model_id": …})
```

A family with nothing to search (`linear_regression`) takes the same path: `NoSearchRequired` yields one candidate, the search run holds one trial, and the UI's Confirm step shows one row. No branch anywhere distinguishes it (S-6.23.4).

Failure flows: `ERR_VALIDATION_PERIOD_REQUIRED` is raised before any fit, so a search job that fails this way writes no run row. A trial whose repeats all raise is recorded with a null mean and the search continues; only a search in which *every* trial failed raises `ERR_SEARCH_DEGENERATE` and fails the job, after the run and trial rows are committed, so the user can see what was attempted. A cancel between candidates leaves the run row with the trials completed so far and `abandoned_early = false`; the job ends `cancelled` and no artifact exists, so nothing downstream can read a partial search as a finished one. A fit job that fails after `save` but before the row insert leaves an orphan artifact file, which the digest-and-row reconciliation of S-15.4 reports.

### S-9.4 Strategy version state

Versions are immutable and have no state machine. A strategy's lifecycle is `active` → `archived` (one-way, `archived_at` set); archived strategies are excluded from `GET /api/strategies` unless `include_archived=true`, and their runs remain readable.

---

## S-10 Error handling

Serves: all.

### S-10.1 Mechanism

`app/exceptions/domain_error.py` defines `DomainError(Exception)` with `error_code: str`, `message: str`, `http_status: int`, `details: dict`. Every exception in `app/exceptions/` is one class per file deriving from it. `app.main` registers exactly one handler, `app/exception_handlers/domain_error_handler.py::handle_domain_error`, which logs at `WARNING` for `4xx` and `ERROR` for `5xx` and returns the S-8.1 error body. A second handler maps `pydantic.ValidationError` to `422 ERR_VALIDATION`. A third catches `Exception` and returns `500 ERR_INTERNAL` with the traceback logged and never returned in the body. No other `try`/`except` in the codebase converts an exception to an HTTP response.

Messages live in `app/constants/errors.py` as `ERROR_MESSAGES: dict[str, str]` keyed by the error code; no message literal appears at a raise site.

### S-10.2 Error table

| Code | Trigger | Detection | Response | Log level | Retry or recovery |
|---|---|---|---|---|---|
| `ERR_VALIDATION` | malformed or unknown request field | Pydantic `extra="forbid"` | 422, per-field details | WARNING | caller fixes the body |
| `ERR_UNKNOWN_SYMBOL` | symbol id or name absent | repository lookup | 404 | WARNING | none |
| `ERR_UNKNOWN_EXCHANGE` | exchange key with no registered adapter | `ExchangeRegistry.get` | 404 | WARNING | none |
| `ERR_INVALID_SYMBOL_FORMAT` | symbol fails the adapter's pattern | `ExchangeAdapter.validate_symbol` | 422 | WARNING | none |
| `ERR_UNSUPPORTED_VENDOR` | the adapter cannot build a vendor symbol for that vendor | `ExchangeAdapter.to_vendor_symbol` | 422 | WARNING | none |
| `ERR_UNKNOWN_VENDOR` | vendor key with no registered repository | `PriceSourceRegistry.get` | 404 | WARNING | none |
| `ERR_UNSUPPORTED_TIMEFRAME` | timeframe with no registered repository or vendor support | `BarRepositoryRegistry.get` | 422 | WARNING | none |
| `ERR_UNKNOWN_COST_MODEL` / `ERR_UNKNOWN_IMPACT_MODEL` / `ERR_UNKNOWN_POSITION_SIZER` / `ERR_UNKNOWN_BENCHMARK_POLICY` / `ERR_UNKNOWN_METRIC` / `ERR_UNKNOWN_TUNER` / `ERR_UNKNOWN_LABEL_BUILDER` / `ERR_UNKNOWN_STRATEGY_KIND` / `ERR_UNKNOWN_EXPORT_FORMAT` | a registry key with no registered member | the owning registry's `get` | 404 for a path id, 422 for a body or query field | WARNING | read the catalog endpoint |
| `ERR_COST_MODEL_NOT_FOR_EXCHANGE` | cost model not registered for that venue | `CostModelFactory.create` | 422 | WARNING | pick a listed model |
| `ERR_UNKNOWN_RULE_OPERATOR` | operator key with no registered operator | `ConditionOperatorRegistry.get` | 422 | WARNING | read the catalog endpoint |
| `ERR_UNSORTABLE_METRIC` | `order_by` names a metric with no promoted column | runs router | 422 | WARNING | sort by a listed key |
| `ERR_REGISTRY_INCONSISTENT` | a stored plugin key has no registered implementation at startup | the S-15.4 consistency check | 503 on `/health` | ERROR | register the implementation or migrate the rows |
| `ERR_LEARNER_SERIALIZER_MISSING` | a learner family has no registered serializer | `LearnerSerializerRegistry.get` | 500 | ERROR | register the serializer; a new learner is incomplete without one |
| `ERR_SYMBOL_EXISTS` | duplicate `(exchange, symbol)` | unique violation | 409 | WARNING | none |
| `ERR_SYMBOL_IN_USE` | delete with dependent strategies | FK `RESTRICT` | 409 | WARNING | archive the strategy first |
| `ERR_PRICE_DOWNLOAD_FAILED` | vendor error or timeout after `max_retries` | `YFinancePriceSourceRepository` | job `failed` | ERROR | automatic backoff inside the adapter, then manual re-run |
| `ERR_PRICE_RESPONSE_EMPTY` | zero rows for a range with known trading days | adapter | job `failed` | WARNING | manual re-run with a different range |
| `ERR_CALENDAR_NOT_COVERED` | request range outside `trading_days` | `TradingCalendarService.assert_covers` | 409 | WARNING | sync the calendar first |
| `ERR_CALENDAR_RANGE` | `shift_trading_days` leaves the stored calendar | calendar service | 409 | WARNING | extend the calendar |
| `ERR_INSUFFICIENT_HISTORY` | leading null rows exceed `MAX_LISTING_LAG_ROWS` and `listed_on` is null | sync service | job `failed` | WARNING | set `listed_on` |
| `ERR_NO_BAR_DATA` | symbol has no bar in range | `BarRepository` | 404 | WARNING | ingest first |
| `ERR_UNKNOWN_INDICATOR` | unregistered indicator key | `IndicatorRegistry.get` | 404 | WARNING | none |
| `ERR_PARAMETER_OUT_OF_RANGE` | value outside the `ParameterSpec` bounds or kind | `ParameterResolver` | 422 | WARNING | none |
| `ERR_UNKNOWN_PARAMETER` | a `parameter_choices` entry naming a parameter the owner does not declare | `ParameterResolver` | 422 | WARNING | none |
| `ERR_PERIOD_INVERTED` | a period whose end is not after its start | `WindowValidator` | 422 | WARNING | none |
| `ERR_PERIOD_NOT_TRADING_DAY` | a period bound that is not a stored trading day | `WindowValidator` | 422 | WARNING | none |
| `ERR_PERIOD_TOO_SHORT` | a period with fewer than `MINIMUM_PERIOD_TRADING_DAYS` trading days | `WindowValidator` | 422 | WARNING | widen the period |
| `ERR_VALIDATION_PERIOD_REQUIRED` | a search or an ML version save with no validation period | `HyperparameterSearchService`, strategy service | 422 | WARNING | set the validation period |
| `ERR_UNKNOWN_SEARCH_METHOD` | no search method registered for the version's `learner_key` | `HyperparameterSearchRegistry.get` | 404 | WARNING | none |
| `ERR_SEARCH_DEGENERATE` | no trial produced a finite objective | `HyperparameterSearchService` | job `failed` | ERROR | widen the validation period or check the feature set |
| `ERR_SEARCH_RUN_NOT_FOUND` | unknown search run id | `SearchRunRepository` | 404 | WARNING | none |
| `ERR_AMBIGUOUS_FIT_SOURCE` | a fit request supplying both a trial and explicit hyperparameters, or neither | `ModelFitService` | 422 | WARNING | supply exactly one |
| `ERR_TRIAL_NOT_IN_SEARCH` | `trial_id` does not belong to `search_run_id` | `ModelFitService` | 422 | WARNING | none |
| `ERR_SEARCH_RUN_VERSION_MISMATCH` | the search run belongs to another strategy version | `ModelFitService` | 422 | WARNING | none |
| `ERR_INSUFFICIENT_WARMUP` | calendar cannot supply the warmup bars | `IndicatorService` | 409 | WARNING | ingest earlier history |
| `ERR_INDICATOR_NAN` | a null survives the evaluation slice | `IndicatorService` | 500 | ERROR | bug; never expected after warmup |
| `ERR_DEGENERATE_LABELS` | a label class absent, or too few training rows | `ForwardReturnLabelBuilder` | job `failed` | WARNING | widen the training window |
| `ERR_DISCRETIZER_NOT_FITTED` | `transform` before `fit` | discretizer | 500 | ERROR | bug |
| `ERR_DISCRETIZER_REQUIRED` | `q_learning` without a discretization config | `MLStrategy` | 422 | WARNING | add the config |
| `ERR_STATE_OUT_OF_RANGE` | state index outside `[0, num_states)` | `QLearningLearner` | 500 | ERROR | bug or `bin_count` mismatch |
| `ERR_LEARNER_NOT_TRAINED` | `query` before `add_evidence` | learner | 409 | WARNING | train the version |
| `ERR_FEATURE_MISMATCH` | evaluation columns differ from the trained set | `MLStrategy` | 409 | WARNING | retrain the version |
| `ERR_UNKNOWN_RULE_COLUMN` | condition names an absent column | `RuleEvaluator` | 422 | WARNING | fix the rule |
| `ERR_RULE_TOO_DEEP` | tree deeper than `MAX_RULE_DEPTH` | Pydantic validator | 422 | WARNING | simplify the rule |
| `ERR_SHORT_NOT_ALLOWED` | negative target position without `allow_short` | `ManualRuleStrategy` / `PortfolioSimulator` | 422 / job `failed` | WARNING | enable `allow_short` |
| `ERR_INSUFFICIENT_CASH` | a trade would drive cash negative | `PortfolioSimulator` | job `failed` | WARNING | raise capital or lower the capital fraction |
| `ERR_TRADE_PRICE_MISSING` | trade date absent from prices | `PortfolioSimulator` | 500 | ERROR | bug |
| `ERR_NON_INTEGRAL_TRADE` | non-integer share delta | `TradeBuilder` | 500 | ERROR | bug |
| `ERR_ZERO_POSITION_SIZE` | sizer yields 0 shares for a non-zero position | `TradeBuilder` | 422 | WARNING | raise capital |
| `ERR_INVALID_TRADE_SIZE` | `shares <= 0` reaching the cost model | cost model | 500 | ERROR | bug |
| `ERR_SERIES_TOO_SHORT` | fewer than 2 bars | `MetricsService` | 422 | WARNING | widen the window |
| `ERR_WINDOW_OVERLAP` | backtest window intersects the training window | `WindowValidator` | 409 | WARNING | move the window |
| `ERR_INSUFFICIENT_PURGE` | fewer than `PURGE_TRADING_DAYS` days between training and evaluation | `WindowValidator` | 409 | WARNING | move the window |
| `ERR_STRATEGY_NOT_FOUND` / `ERR_STRATEGY_VERSION_NOT_FOUND` / `ERR_RUN_NOT_FOUND` / `ERR_JOB_NOT_FOUND` / `ERR_SEARCH_RUN_NOT_FOUND` | unknown id | repository | 404 | WARNING | none |
| `ERR_STRATEGY_NAME_TAKEN` | duplicate active name | unique index | 409 | WARNING | rename |
| `ERR_STRATEGY_ALREADY_ARCHIVED` | archive twice | service | 409 | WARNING | none |
| `ERR_TRAINING_NOT_APPLICABLE` | train a manual strategy | service | 409 | WARNING | none |
| `ERR_TRAINED_MODEL_MISSING` | backtest an untrained ML version | orchestrator | 409 | WARNING | train first |
| `ERR_MODEL_ARTIFACT_CORRUPT` | SHA-256 mismatch on load | artifact repository | job `failed` | ERROR | retrain |
| `ERR_ARTIFACT_VERSION_UNSUPPORTED` | `format_version` above the code's maximum | artifact repository | 409 | WARNING | retrain |
| `ERR_JOB_NOT_CANCELLABLE` | cancel a terminal job | `JobRepository` | 409 | WARNING | none |
| `ERR_JOB_ABANDONED` | attempts exhausted after worker death | `release_stale` | job `failed` | ERROR | re-enqueue manually |
| `ERR_TOO_MANY_RUNS` | more than `MAX_COMPARISON_RUNS` ids | router validator | 422 | WARNING | select fewer |
| `ERR_MIGRATION_PENDING` | Alembic head mismatch | `GET /health` | 503 | ERROR | run `alembic upgrade head` |
| `ERR_DATABASE_UNAVAILABLE` | connection failure | engine | 503 | ERROR | start Postgres |
| `ERR_INTERNAL` | anything unhandled | catch-all handler | 500 | ERROR | read the log |

No retry is automatic except the vendor backoff inside S-6.2 and the stale-job release of S-6.18. Nothing is retried on a `4xx`-mapped domain error, because every one of them is a user input or state problem that a retry cannot change.

---

