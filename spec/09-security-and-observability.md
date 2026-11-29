# 09 — Security, Privacy and Observability

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

## S-14 Security and privacy

Serves: R-1.

Trust boundaries:

| Boundary | Direction | Control |
|---|---|---|
| Browser → API | inbound | CORS restricted to `FRONTEND_ORIGIN`; `API_HOST` defaults to `127.0.0.1` so the API is not reachable off the machine unless the user changes it; the README states plainly that the platform has no authentication and must not be bound to `0.0.0.0` on a shared network |
| API → Postgres | outbound | credentials only from `DATABASE_URL`; parameterized SQLAlchemy statements everywhere, no string-built SQL, no `text()` with interpolated user input — this is the SQL-injection control |
| Worker → Yahoo Finance | outbound | only `vendor_symbol` leaves the machine; no user identity, file path or strategy content is ever sent; the adapter sends no custom `User-Agent` carrying user data |
| Worker → filesystem | local | `MODEL_ARTIFACT_DIR` paths are composed from `strategy_version_id` and a server-generated `uuid4`, never from request input, so a path-traversal value cannot reach the filesystem; `ArtifactLocation` is validated to resolve inside `MODEL_ARTIFACT_DIR` with `Path.resolve().is_relative_to(...)` before any read or write |

Abuse cases and mitigations:

| Abuse case | Mitigation |
|---|---|
| A crafted model artifact executes code on load | artifacts are `numpy.savez_compressed` of named arrays, loaded with `allow_pickle=False`; pickle and `joblib` are not used anywhere (S-6.17) |
| A crafted body selects an unregistered implementation key | every plugin key is resolved through its registry, which raises a typed `ERR_UNKNOWN_*`; no key is ever used to build a module path, an import or a file path, so a registry miss cannot become code execution |
| A crafted strategy config triggers unbounded compute | `MAX_RULE_NODES`, `MAX_RULE_DEPTH`, `MAX_INDICATOR_WINDOW`, parameter bounds in every `ParameterSpec`, `sample_count` bounds, `JOB_TIMEOUT_SECONDS` |
| A crafted export or symbol value injects a formula into CSV | every CSV field beginning with `=`, `+`, `-`, `@`, tab or carriage return is prefixed with a single quote by `CsvSafeWriter` before streaming |
| A crafted rule or symbol value renders as HTML | React escapes by default and `dangerouslySetInnerHTML` appears nowhere in the frontend |
| A traversal path in `artifact_path` reads an arbitrary file | the containment check above |
| A large `limit` exhausts memory | `limit` capped at 200; equity curves stream in batches of `EQUITY_INSERT_BATCH_SIZE` |

Data classification: market data is public; strategy configurations, model artifacts and run results are the user's private research and never leave the machine. There is no telemetry, no crash reporting and no outbound call other than the vendor price fetch. Secrets: none are required in Phase 1; `DATABASE_URL` is the only credential and lives in `.env`, which `.gitignore` excludes. No credential value appears in any spec, test, fixture or log — logs redact `DATABASE_URL` to its scheme, host and database name.

---

## S-15 Observability

Serves: R-12.

### S-15.1 Logging
`structlog` over the standard library, JSON by default (`LOG_FORMAT`). Fields on every record: `timestamp`, `level`, `logger`, `event`, `request_id` (API, from an `X-Request-Id` header or a generated `uuid4`), `job_id`, `worker_id`, `job_type`, `strategy_version_id`, `backtest_run_id`, `duration_ms`, `error_code`. Levels: `DEBUG` for per-bar simulator detail (off by default), `INFO` for job lifecycle and HTTP access, `WARNING` for every `4xx`-mapped domain error, `ERROR` for `5xx` and for job failure with the traceback. Named events, so logs are greppable: `job.enqueued`, `job.claimed`, `job.progress`, `job.succeeded`, `job.failed`, `job.cancelled`, `job.released_stale`, `market_data.symbol_synced`, `training.completed`, `backtest.period_completed`, `strategy.parameters_resolved`, `search.candidate_completed`, `search.recommended`, `model.fit_confirmed`, `http.request`.

### S-15.2 Metrics
`GET /api/metrics/summary` returns counters computed from Postgres, not an external metrics backend (R-1 forbids extra infrastructure): `jobs_by_status`, `median_job_duration_seconds_by_type`, `symbols_total`, `bars_total`, `last_calendar_date`, `runs_total`, `failed_jobs_last_24h`. The Jobs page renders these.

### S-15.3 Tracing
`configure_tracing(settings)` exists as a seam and installs a no-op tracer in Phase 1. A later OpenTelemetry exporter is a change inside that one function.

### S-15.4 Alerts and guard checks
There is no alerting daemon in a local single-user tool. The equivalent guard rails run in CI and locally through `make check`:
- `ruff` and `mypy --strict` on `app/`.
- `import-linter` enforcing the S-4 layering contract: `domain` must not import `repositories`, `services`, `routers`, `sqlalchemy` or `fastapi`; `app.domain` (excluding `app.domain.exchanges`) must not import `app.constants.exchanges`, which is the automated form of "no venue knowledge outside the adapter" (R-18).
- `tests/unit/test_registry_contracts.py`, the R-18 guard: it iterates every registry of S-24 and asserts each member satisfies its ABC, has a unique non-empty `key`, exposes a `ParameterSpec` for every constructor argument that is not an injected collaborator, and round-trips through the catalog serializer. A new implementation that forgets a field fails here rather than at runtime (AC-ext-1).
- `tests/unit/test_no_entity_branching.py`: an AST check that no module under `app/services/` or `app/routers/` compares a variable named `*_key`, `kind`, `job_type` or `timeframe` against a string literal, which is the mechanical form of "the branch lives in the registry, not the caller" (AC-ext-2).
- `tests/integration/test_registry_consistency.py` and the matching startup check: every distinct plugin key stored in Postgres has a registered implementation, else `ERR_REGISTRY_INCONSISTENT`.
- `tests/integration/test_artifact_reconciliation.py` and the matching `make check` step: every `trained_models` row's `artifact_path` exists with a matching digest, and every file under `MODEL_ARTIFACT_DIR` has a row. An orphan file is what a fit job that died between `save` and the row insert leaves behind (S-9.5), and it is reported rather than deleted, because deleting a user's model file on a check is not this tool's decision.
- `alembic check` for model/migration drift, and the `pytest` suites. The Jobs page surfaces `failed_jobs_last_24h` as the user-facing equivalent of an alert.

---

