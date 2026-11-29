# 11 — Test Plan, Edge Cases, Seams and Break Anchors

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

## S-17 Test plan

Suite commands (from `backend/`): unit `pytest tests/unit -q`; integration `pytest tests/integration -q`; API contract `pytest tests/api -q`; full `pytest -q`. From `frontend/`: component `npx vitest run`; end to end `npx playwright test`. `make check` runs `ruff`, `mypy --strict app`, `import-linter`, `alembic check`, then all five suites.

Shared rules, applied to every block below so they are not repeated in each:
- **Postgres is real**, in a `testcontainers` container, for every integration and API case. The database is never mocked — not for a constraint, not for a query (`postgres-conventions`).
- **The only mock permitted at any level is `PriceSourceRepository`**, stubbed at that class boundary. Reason: Yahoo Finance publishes no sandbox and no fixed dataset, so a real call would make every case non-deterministic and network-dependent. Fakes (hand-written in-memory implementations of an ABC, not mock objects) are used for repositories in unit tests.
- **Isolation**: the database name, the API port, the Vite port, `MODEL_ARTIFACT_DIR` and every temp directory derive from the `TEST_NAMESPACE` environment variable, so parallel task suites never collide.
- **Credentials**: Phase 1 needs none. Where a test needs `QP_DATABASE_URL`, the test reads the variable name; no value appears in any test, fixture or this spec.
- **Determinism**: every test that touches a learner or a sizer injects `numpy.random.default_rng(<fixed seed>)`. No test reads global `numpy.random`.
- **Mutation testing**: `mutmut` is run by `mutation-check` in a throwaway worktree, and only over `app/domain/`. Reason: the domain package holds every numerical rule, where a surviving mutant is a real gap; the routers, repositories and registries are covered by contract and integration cases where mutation testing mostly produces equivalent mutants.

| Component | Profile | Levels and cases | Real vs mocked | Fixtures and test data | Planned breaks |
|---|---|---|---|---|---|
| S-6.0 Exchange adapter | Python microservice | unit: AC-ext-1, AC-ext-3 (adapter half); integration: AC-ext-3 | all real; no collaborators to mock | `TestExchangeAdapter` fixture with a 3-day calendar and `trading_days_per_year = 200` | B-1 |
| S-6.1 Settings and bootstrap | Python microservice | contract: AC-boot-1, AC-boot-2, AC-boot-3 | real Postgres; AC-boot-2 downgrades `alembic_version` | `.env.test` built from `TEST_NAMESPACE` | B-2 |
| S-6.2 Price source adapter | Python microservice | unit: AC-ingest-4 | the `yfinance.download` call is the single permitted stub (reason above) | `tests/fixtures/yf_reliance_60d.json`, plus a malformed variant with `high < low` on 2024-03-05 | B-3 |
| S-6.3 Calendar and sync | Python microservice | integration: AC-ingest-1, AC-ingest-2, AC-ingest-3, AC-cal-1, AC-cal-2; unit: AC-cal-3 | real Postgres; `PriceSourceRepository` faked | `^NSEI` 250-date calendar fixture; a symbol series with 3 interior gaps | B-4, B-5 |
| S-6.4 Bar repository | Postgres | integration: AC-cal-2 (fill flags), AC-leak-2; migration up/down/up on a populated database; one rejection case per `CHECK`, `UNIQUE` and foreign key of S-7.0–S-7.3 | real database only | 500 seeded bars for 2 symbols | B-6 |
| S-6.5 Indicators | Python microservice | unit: AC-ind-2, AC-ind-4; contract: AC-ind-1, AC-ind-3; integration: AC-leak-2 | pure functions, nothing mocked; the service case uses a seeded database | a 300-bar deterministic close series with hand-computed expected values | B-7 |
| S-6.6 Learners | Python microservice | unit: AC-learn-1 … AC-learn-5; contract: AC-learn-6 | nothing mocked; `Generator(42)` injected | `linear_dataset.npz`, `step_function_dataset.npz`, a 3-class synthetic set, a 4-state reward world (S-25.7) | B-8, B-9 |
| S-6.7 Labeling | Python microservice | unit: AC-lbl-1, plus `DegenerateLabelError` and discretizer fit-on-train-only | nothing mocked | a 200-bar series with hand-computed forward returns, a monotone series (one class only, for the degenerate case) and `sine_prices.csv` | B-10 |
| S-6.8 Parameter resolution | Python microservice | unit: AC-tune-1; contract: AC-tune-5, AC-tune-6, AC-tune-7 | nothing mocked: `registry_lookup` is a plain callable returning the fixture owner's `ParameterSpec` tuple, so no abstraction needs standing in | a fixture owner declaring one `int` (`window`, 2–250, default 20), one `float` (`num_std`, 0.5–5.0, default 2.0) and one `enum` parameter | B-11, B-12 |
| S-6.9 Manual rule strategy | Python microservice | unit: AC-manual-1, AC-manual-3; contract: AC-manual-4; integration: AC-manual-2 | nothing mocked | a handcrafted indicator frame with a known crossing pattern per operator | B-13 |
| S-6.10 ML strategy | Python microservice | unit: the confidence filter, the holding-period filter, `FeatureColumnMismatchError`, the `allow_short` clamp | `Learner` stubbed with scripted predictions and confidences. Reason: the cases under test are the filters, which a trained model would make non-deterministic | scripted prediction vectors | B-14 |
| S-6.11 Trade builder | Python microservice | unit: AC-leak-1, `ZeroPositionSizeError` | `PositionSizer` real | a 20-bar position series with a signal on bar 10 | B-15 |
| S-6.12 Cost models | Python microservice | unit: AC-cost-1, AC-cost-2, the `FlatCommissionCostModel` parity line, `InvalidTradeSizeError` | nothing mocked | the default rate table of S-11.4 and hand-computed expected components | B-16 |
| S-6.13 Simulator | Python microservice | unit: AC-sim-1 … AC-sim-5, AC-short-2 | nothing mocked | `ml4t_orders_01.csv` plus its recorded portfolio values (S-25.7) | B-17, B-18 |
| S-6.14 Metrics | Python microservice | unit: AC-met-1, AC-met-2, AC-met-3; integration: AC-ext-4 | nothing mocked | analytic series: constant growth, a 20% drawdown with full recovery, a single bar | B-19 |
| S-6.15 Benchmark | Python microservice | integration: AC-bench-1 | real Postgres | 100 seeded `^NSEI` bars | B-20 |
| S-6.16 Orchestrator | Python microservice | integration: AC-ml-2, AC-ml-4, AC-repro-1; contract: AC-ml-3, AC-leak-3, AC-leak-4 | real Postgres and a real artifact directory; `PriceSourceRepository` faked during seeding only | a seeded 600-bar symbol, a trained version, a corrupted artifact copy | B-21, B-22 |
| S-6.17 Training data builder and artifact store | Python microservice | integration: AC-ml-1, AC-ml-4 (digest half) | real Postgres, real temporary `MODEL_ARTIFACT_DIR` | 400 seeded bars; a byte-flipped artifact | B-23 |
| S-6.18 Jobs | Python microservice | integration: AC-job-1, AC-job-2, AC-job-3, AC-job-5; contract: AC-job-4 | real Postgres; handlers replaced by test handlers that sleep, raise or check cancellation. Reason: the unit under test is the claim/heartbeat/cancel protocol, not the work | a 10-job queue | B-24, B-25 |
| S-6.19 Routers | Python microservice | contract: every `AC-*` case whose entry point is an HTTP path | real Postgres through the `httpx` test client; no service is mocked | the seeded fixture database | B-26, B-27 |
| S-6.20 Frontend | React frontend | component: AC-ui-1, AC-ui-2, AC-ext-5; end to end: AC-ui-3 | component tests mock at the service layer only (reason: component behavior must not depend on a running backend); Playwright runs against the real backend and a real database | recorded catalog, run and job JSON responses; a Playwright seed script that ingests 200 bars for one symbol | B-28, B-29, B-30 |
| S-6.21 Window validation | Python microservice | unit: AC-per-1, AC-per-2; contract: AC-per-3; integration: AC-per-4 | nothing mocked; the calendar is a real seeded `trading_days` table, because a purge gap counted in trading days is exactly what a fake calendar would get wrong | a calendar fixture covering 2015-2024 including a four-day Diwali closure, so the gap is not a weekday count | B-32, B-33 |
| S-6.22 Hyperparameter search service | Python microservice | unit: AC-hps-3; integration: AC-hps-1, AC-hps-2, AC-hps-4, AC-hps-9, AC-hps-10 | `ValidationScorer` scripted for the unit cases, reason: the band, ranking and recommendation assertions must not depend on market data; real Postgres, real learners and the real `TrainingDataBuilder` for the integration cases | the `TwoCandidateSearch` fixture member, a seeded 2000-bar symbol, and a scorer returning a fixed score per combination | B-34, B-35 |
| S-6.23 The four search methods | Python microservice | contract: AC-hps-8; integration: AC-hps-1 (sweep), AC-hps-2 (grid), AC-hps-9 (none) | nothing mocked: each method's `enumerate_candidates` and `recommend` are pure and asserted directly against the S-11.8 constants | the candidate tuples read from `constants/search.py`, so the test fails when a list is edited without intent | B-36 |
| S-6.24 Model fit after confirmation | Python microservice | integration: AC-hps-5, AC-hps-6; contract: AC-hps-7 | real Postgres and a real temporary artifact directory, because the case is about what the row and the file record | a succeeded search run holding three trials, one of them recommended | B-37 |
| S-24 registries (cross-cutting) | Python microservice | unit: AC-ext-1, AC-ext-2; integration: AC-ext-3, AC-ext-4 | nothing mocked | `TestExchangeAdapter`, `SortinoRatioCalculator`, both registered only inside the fixture | B-31 |

Queries are tested by `AC-cal-2`, `AC-leak-2`, `AC-ml-2`, `AC-bench-1` and the runs-list ordering case; no `SELECT *` appears in `app/`, which the `ruff` custom rule in `make check` enforces.

**Evals**: not applicable. There is no LLM component (S-13), so no dataset, grader, judge, threshold or cost cap exists.

## S-18 Edge-case catalog

| Category | Cases | Or why it doesn't apply |
|---|---|---|
| Input | unknown request key rejected (`extra="forbid"`); a `parameter_choices` key naming an undeclared parameter (AC-tune-7); `mode:"auto"` rejected by the one-member `Literal` (AC-tune-7); missing required field; explicit `null` in a non-nullable field; empty string in a required string; empty `symbol_ids` list; `limit` above 200; `limit = 0`; an unregistered plugin key on every registry-backed field (`ERR_UNKNOWN_*`); a symbol failing the adapter pattern (`ERR_INVALID_SYMBOL_FORMAT`); a rule tree at exactly `MAX_RULE_DEPTH` (accepted) and one deeper (AC-manual-4) |
| Boundaries | a 2-bar series (minimum for metrics) and a 1-bar series (AC-met-3); `leaf_size = 1` and `leaf_size = len(rows)`; `bags = 1`; a parameter at exactly its `minimum` and `maximum` (accepted) and one step beyond each (AC-tune-5); a purge gap of exactly `PURGE_TRADING_DAYS` at each boundary (accepted, AC-per-1) and one trading day fewer (AC-per-2, AC-per-3); a validation period of exactly `MINIMUM_PERIOD_TRADING_DAYS` and one day fewer (`ERR_PERIOD_TOO_SHORT`); a search of exactly one candidate (AC-hps-9); two trials whose means differ by less than one standard error (AC-hps-3); a backtest window of exactly `PURGE_TRADING_DAYS` days after training (accepted) and one day fewer (AC-leak-4); the first and last stored trading day as window bounds; `std_daily_return == 0` → `sharpe_ratio == 0.0`, not a division error (AC-met-1); a trade on the first bar and on the last bar; warmup needing exactly the earliest stored bar |
| Dependency failures | vendor timeout, vendor HTTP error, vendor empty response, vendor malformed bar (AC-ingest-3, AC-ingest-4); Postgres unavailable at startup (`ERR_DATABASE_UNAVAILABLE`); Postgres connection dropped mid-job (the job fails and `release_stale` returns it); migration behind head (AC-boot-2); artifact file deleted from disk while the row exists; artifact file corrupted (AC-ml-4) |
| Concurrency | two workers draining one queue, each job run exactly once (AC-job-5); a cancel arriving between claim and the first checkpoint; a worker killed mid-job, then `release_stale` (`ERR_JOB_ABANDONED` after `MAX_JOB_ATTEMPTS`); two identical sync requests with the same `idempotency_key` producing one job; two concurrent version inserts for one strategy, resolved by `UNIQUE (strategy_id, version_number)` with a retry |
| State | training a manual strategy (`ERR_TRAINING_NOT_APPLICABLE`); searching a version with no validation period (`ERR_VALIDATION_PERIOD_REQUIRED`); fitting from a search that belongs to another version (AC-hps-7); fitting with both a trial and explicit hyperparameters (AC-hps-7); a cancelled search leaving trials but no artifact (AC-hps-10); backtesting an untrained ML version (AC-ml-3); cancelling a terminal job (AC-job-4); archiving twice (`ERR_STRATEGY_ALREADY_ARCHIVED`); running against an archived strategy's version (permitted — runs must stay reproducible); a version whose active artifact was superseded mid-backtest (the run holds the `trained_model_id` it resolved at start); an out-of-sample period failing after in-sample committed (S-9.3) |
| Security | a cross-origin preflight refused (AC-boot-3); a traversal value in an artifact path refused by the containment check; a symbol beginning with `=` written to CSV with the injection guard (AC-exp-1); a plugin key crafted to look like a module path, which is only ever a dictionary lookup (S-24.0); an oversized rule tree and an out-of-bounds indicator window, both bounded by `ParameterSpec`; `limit` capped so a list cannot exhaust memory |
| Data | a symbol with 3 interior missing trading days, filled and flagged (AC-cal-2); a symbol with leading nulls beyond `MAX_LISTING_LAG_ROWS` (`ERR_INSUFFICIENT_HISTORY`); a symbol delisted mid-window (trailing fill, flagged); a zero-volume bar (accepted); a duplicate vendor date (de-duplicated by the adapter); a re-sync with unchanged data writing nothing (AC-ingest-2); a label set missing a class (`ERR_DEGENERATE_LABELS`); an all-zero trade frame (AC-sim-4); a price of exactly 0 rejected by the `CHECK` |
| LLM behavior | not applicable — no LLM component (S-13) |
| Frontend loading, empty and error states | every data-driven component has all three, covered generically by AC-ui-1 for the runs list and asserted per component in its own Vitest case: symbol table, calendar card, sync panel, strategies table, catalog selects, rule editor, runs list, run detail metric grid, equity chart, trade table, comparison table, jobs list |
| Extensibility | a registered member missing a `ParameterSpec` or a `key` (AC-ext-1); a search method yielding a hyperparameter its family does not declare, and one with `repeat_count = 0` (AC-ext-1, AC-hps-8); a service branching on an entity key (AC-ext-2); a second exchange used end to end (AC-ext-3); a new metric appearing in runs, catalog and tuning objectives at once (AC-ext-4); a catalog entry the frontend has never seen (AC-ext-5); a stored plugin key with no registered member (`ERR_REGISTRY_INCONSISTENT`) |

## S-22 Testability seams

Serves: R-18 and every requirement with an integration or contract case.

| Seam | Qualified name | What a test substitutes | Used by cases |
|---|---|---|---|
| Settings | `app.config.settings.Settings` | a `Settings` instance built from `TEST_NAMESPACE`; `get_settings` is overridden with `app.dependency_overrides[get_settings]` | every contract and integration case |
| Dependency graph | `app.dependencies.build_dependencies(settings) -> Dependencies` | the whole wiring object; a test swaps one field (for example the price source) and keeps the rest real | AC-ingest-*, AC-ml-*, AC-job-* |
| App factory | `app.main.create_app(settings)` | a fresh app per test module, so no global state leaks between modules | every contract case |
| Worker entry | `app.worker.run_worker(settings)` and `JobWorker.run_once()` | `run_once` is called directly instead of `run_forever`, so a job test needs no thread | AC-job-1 … AC-job-4 |
| Price source | `app.repositories.price_source_repository.PriceSourceRepository` | `FakePriceSourceRepository(frames: dict[str, DataFrame])`, registered under `vendor_key="fake"` | AC-ingest-*, AC-cal-*, every seeded integration case |
| Bar repository | `app.repositories.bar_repository.BarRepository` | real in integration tests; `InMemoryBarRepository` in unit tests of `IndicatorService` and `BenchmarkService` | AC-ind-*, AC-bench-1 |
| Randomness | the `random_state: numpy.random.Generator` constructor parameter of `RandomTreeLearner`, `BaggingLearner`, `RandomForestLearner`, `QLearningLearner`; `BacktestOrchestrator` is the only place one is created, from `request.seed` | `numpy.random.default_rng(42)` | AC-learn-3, AC-learn-4, AC-repro-1 |
| Clock | `app.services.clock.Clock` protocol with `now() -> datetime`, injected into `JobRepository` and `ProgressReporter` | `FixedClock(instant)` and `AdvancingClock(step)` for heartbeat-timeout and stale-release cases | AC-job-5, the `ERR_JOB_ABANDONED` case |
| Parameter spec lookup | the `registry_lookup: Callable[[str], tuple[ParameterSpec, ...]]` constructor parameter of `ParameterResolver` | a lambda returning the fixture owner's three `ParameterSpec`s, so a resolver case needs no registry | AC-tune-1, AC-tune-5, AC-tune-6, AC-tune-7 |
| Validation scorer | `app.services.validation_scorer.ValidationScorer` | `ScriptedValidationScorer(scores_by_candidate)`, which returns a fixed score per hyperparameter combination. Reason: a real fit plus validation backtest per trial would make the band, ranking and recommendation assertions depend on market data rather than on the aggregation under test | AC-hps-3, AC-hps-4 |
| Search method | `app.domain.search.hyperparameter_search.HyperparameterSearch` | `TwoCandidateSearch`, a fixture member yielding two combinations with `repeat_count = 2`, registered into a fresh registry | AC-hps-3, AC-hps-10 |
| Trading calendar | `app.services.trading_calendar_service.TradingCalendarService` | a calendar fixture seeded with a known holiday run, so the purge gap is counted in trading days and not in calendar days | AC-per-1, AC-per-2, AC-per-3 |
| Learner | `app.domain.learners.learner.Learner` | `ScriptedLearner(predictions, confidences)` | the S-6.10 filter cases |
| Artifact store | `app.repositories.model_artifact_repository.ModelArtifactRepository` | real `FileSystemModelArtifactRepository` pointed at `tmp_path`; the setting is `QP_MODEL_ARTIFACT_DIR` | AC-ml-1, AC-ml-4 |
| Every S-24 registry | `ExchangeRegistry`, `PriceSourceRegistry`, `BarRepositoryRegistry`, `IndicatorRegistry`, `LearnerRegistry`, `LearnerSerializerRegistry`, `HyperparameterSearchRegistry`, `LabelBuilderRegistry`, `ConditionOperatorRegistry`, `StrategyKindRegistry`, `CostModelRegistry`, `ImpactModelRegistry`, `MetricRegistry`, `PositionSizerRegistry`, `BenchmarkPolicyRegistry`, `ResultExporterRegistry`, `JobHandlerRegistry` | a fresh registry instance per test, populated by `register_builtin_*` plus the test's own member. No test mutates a module singleton | AC-ext-1 … AC-ext-5 |
| Logging and tracing | `app.observability.logging.configure_logging(settings)`, `app.observability.tracing.configure_tracing(settings)` | a capturing processor asserts the named events and fields of S-15.1; `configure_tracing` installs a no-op tracer | the job lifecycle log assertions |
| Fixture directory | `tests/fixtures/`, pointed at by `QP_TEST_FIXTURE_DIR` | the ML4T parity and synthetic datasets of S-25.7 | AC-sim-5, AC-learn-1, AC-learn-2 |
| Frontend API base | `frontend/src/constants/config.ts::API_BASE_URL` from `VITE_API_BASE_URL` | MSW handlers at the service layer for component tests; the real port for Playwright | AC-ui-1, AC-ui-2, AC-ext-5, AC-ui-3 |

## S-23 Break anchors

Serves: all. Each row names one fixed, unique literal in the implementation, the mutation applied to it, and exactly one acceptance case that must fail as a result. Every case kind is represented: happy (B-6, B-8, B-17, B-19, B-24), failure (B-3, B-11, B-18, B-22, B-27), edge (B-5, B-10, B-15), security (B-2, B-26, B-28), concurrency (B-25), extensibility (B-1, B-31).

| Break | File (`file`) | Anchor literal (`search`, unique in file) | Replace with (`replace`) | Detecting case (`case`) |
|---|---|---|---|---|
| B-1 | `app/domain/exchanges/nse_exchange_adapter.py` | `trading_days_per_year` | `calendar_days_per_year` | AC-ext-1 |
| B-2 | `app/routers/health_router.py` | `ERR_MIGRATION_PENDING` | `ERR_INTERNAL` | AC-boot-2 |
| B-3 | `app/repositories/yfinance_price_source_repository.py` | `ERR_PRICE_DOWNLOAD_FAILED` | `ERR_PRICE_RESPONSE_EMPTY` | AC-ingest-4 |
| B-4 | `app/services/market_data_sync_service.py` | `ON CONFLICT (symbol_id, trade_date) DO UPDATE` | `ON CONFLICT (symbol_id, trade_date) DO NOTHING` | AC-ingest-2 |
| B-5 | `app/services/market_data_sync_service.py` | `.ffill().bfill()` | `.bfill().ffill()` | AC-cal-2 |
| B-6 | `app/repositories/postgres_daily_bar_repository.py` | `ORDER BY trade_date` | `ORDER BY trade_date DESC` | AC-leak-2 |
| B-7 | `app/services/indicator_service.py` | `WARMUP_SAFETY_MULTIPLIER` | `0` | AC-leak-2 |
| B-8 | `app/domain/learners/decision_tree_learner.py` | `LEAF_MARKER` | `0` | AC-learn-2 |
| B-9 | `app/domain/learners/q_learning_learner.py` | `(1 - self.alpha)` | `1` | AC-learn-4 |
| B-10 | `app/domain/labeling/forward_return_label_builder.py` | `round_trip_trade_count * impact` | `0` | AC-lbl-1 |
| B-11 | `app/services/parameter_resolver.py` | `ERR_UNKNOWN_PARAMETER` | `ERR_PARAMETER_OUT_OF_RANGE` | AC-tune-7 |
| B-12 | `app/services/parameter_resolver.py` | `provenance="default"` | `provenance="manual"` | AC-tune-6 |
| B-13 | `app/domain/strategies/operators/crosses_below_operator.py` | `.shift(1)` | `.shift(0)` | AC-manual-1 |
| B-14 | `app/domain/strategies/ml_strategy.py` | `minimum_holding_days` | `0` | AC-ml-2 |
| B-15 | `app/domain/simulation/trade_builder.py` | `execution_delay_days` | `0` | AC-leak-1 |
| B-16 | `app/domain/simulation/india_equity_cost_model.py` | `stamp_duty_fraction_buy` | `Decimal("0")` | AC-cost-1 |
| B-17 | `app/domain/simulation/portfolio_simulator.py` | `cash + (holdings * prices_today).sum()` | `(holdings * prices_today).sum()` | AC-sim-1 |
| B-18 | `app/domain/simulation/portfolio_simulator.py` | `ERR_INSUFFICIENT_CASH` | `ERR_INVALID_TRADE_SIZE` | AC-sim-3 |
| B-19 | `app/domain/metrics/calculators/sharpe_ratio.py` | `math.sqrt(context.trading_days_per_year)` | `1.0` | AC-met-1 |
| B-20 | `app/domain/simulation/buy_and_hold_benchmark_policy.py` | `trading_dates[0]` | `trading_dates[-1]` | AC-bench-1 |
| B-21 | `app/services/window_validator.py` | `ERR_WINDOW_OVERLAP` | `ERR_INSUFFICIENT_PURGE` | AC-leak-3 |
| B-22 | `app/services/backtest_orchestrator.py` | `ERR_TRAINED_MODEL_MISSING` | `ERR_STRATEGY_VERSION_NOT_FOUND` | AC-ml-3 |
| B-23 | `app/repositories/file_system_model_artifact_repository.py` | `hashlib.sha256` | `hashlib.md5` | AC-ml-4 |
| B-24 | `app/services/job_worker.py` | `mark_succeeded` | `mark_failed` | AC-job-1 |
| B-25 | `app/repositories/postgres_job_repository.py` | `FOR UPDATE SKIP LOCKED` | `FOR UPDATE` | AC-job-5 |
| B-26 | `app/main.py` | `allow_origins=[settings.frontend_origin]` | `allow_origins=["*"]` | AC-boot-3 |
| B-27 | `app/routers/runs_router.py` | `ERR_TOO_MANY_RUNS` | `ERR_VALIDATION` | AC-cmp-2 |
| B-28 | `app/domain/export/csv_result_exporter.py` | `FORMULA_PREFIX_CHARACTERS` | `()` | AC-exp-1 |
| B-29 | `frontend/src/components/job-progress.tsx` | `ERROR_STATE_ROLE` | `"status"` | AC-ui-1 |
| B-30 | `frontend/src/components/parameter-control.tsx` | `spec.maximum` | `Number.MAX_SAFE_INTEGER` | AC-ui-2 |
| B-31 | `app/services/catalog_serializer.py` | `definition.parameters` | `()` | AC-ext-1 |
| B-32 | `app/services/window_validator.py` | `ERR_INSUFFICIENT_PURGE` | `ERR_WINDOW_OVERLAP` | AC-per-2 |
| B-33 | `app/services/window_validator.py` | `"validation->test"` | `"training->validation"` | AC-per-3 |
| B-34 | `app/services/hyperparameter_search_service.py` | `STANDARD_ERROR_MULTIPLE` | `0.0` | AC-hps-3 |
| B-35 | `app/services/hyperparameter_search_service.py` | `ERR_SEARCH_DEGENERATE` | `ERR_TRAINING_FAILED` | AC-hps-4 |
| B-36 | `app/domain/search/leaf_size_sweep_search.py` | `key=_leaf_size_of` | `key=_objective_mean_of` | AC-hps-3 |
| B-37 | `app/services/model_fit_service.py` | `ERR_AMBIGUOUS_FIT_SOURCE` | `ERR_SEARCH_RUN_NOT_FOUND` | AC-hps-7 |
