# 00 — Overview, Requirements, Architecture and Decisions

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

| Field | Value |
|---|---|
| Status | Draft |
| Date | 2026-11-29 |
| Version | 1.2.0 |
| Target repository | `/Users/sambhavkhajanchi/srccode/quant-platform` (monorepo: `backend/`, `frontend/`, `infra/`) |
| Requirements | S-2 of this document |
| Reference material | [research/ml4t-inventory.md](research/ml4t-inventory.md), [13-ml4t-reuse-map.md](13-ml4t-reuse-map.md) |

## S-1 Summary

Serves: all.

Phase 1 builds an open-source, local-only quantitative research and backtesting platform for NSE cash-segment equities on daily bars. A user ingests adjusted daily OHLCV into their own Postgres, composes strategies — either rule-based over a built-in indicator catalog or machine-learning strategies over four built-in model families (linear regression, decision tree, random forest, Q-learning) — trains them over an explicit period, and backtests them with an India-specific transaction-cost model against a NIFTY 50 buy-and-hold benchmark. The platform is operated through a React web UI backed by a FastAPI service; all compute and all data stay on the user's machine, and there is no authentication.

The eventual product flow is research → backtest → paper → live. Phase 1 delivers research and backtest only. Paper and live trading are explicitly out of scope (S-19.4), but the cost model, order representation and job model are shaped so a later event-driven execution path can reuse them.

---

## S-2 Requirements served

### S-2.1 Requirement statements

| ID | Priority | Testable statement |
|---|---|---|
| R-1 | must | The whole platform (Postgres, backend, frontend) starts on a single machine from documented commands, serves the UI on a local port, and requires no login or API key. |
| R-2 | must | The platform ingests daily adjusted OHLCV bars for NSE-listed symbols from Yahoo Finance into Postgres for a user-managed symbol universe, and re-running an ingest for the same symbol and date range changes no row count and no bar value. |
| R-3 | must | The platform maintains an NSE trading-day calendar derived from the NIFTY 50 index series and aligns every symbol's bar series to that calendar, forward-then-backward filling gaps. |
| R-4 | must | The platform exposes a catalog of at least six built-in indicators, each with named, typed, defaulted, range-validated parameters, readable over the API so the UI can render parameter controls without hardcoding them. |
| R-5 | must | The platform provides four model families — linear regression, decision tree, random forest, Q-learning — behind one learner interface, each with named, typed, defaulted hyperparameters exposed over the API. |
| R-6 | must | Every indicator parameter is resolved to a concrete value before a strategy version is saved, from either a user-supplied `manual` value validated against the parameter's declared kind and bounds or the parameter's catalog `default`; the resolved value and its provenance are persisted with the strategy version. Deriving an indicator parameter by optimizing an objective is deferred out of Phase 1 (D-6, S-6.8d). |
| R-7 | must | A user composes a rule-based manual strategy as a boolean condition tree over indicator columns that maps to a target position in `{-1, 0, +1}`, persists it, and backtests it. |
| R-8 | must | A user composes an ML strategy by choosing a symbol, a feature set of indicator columns, a labeling rule, a training period and a model family with hyperparameters; training produces a persisted model artifact. |
| R-9 | must | A user holds many strategies; each save creates a new immutable strategy version, and every backtest run and trained model references exactly one version. |
| R-10 | must | A vectorized portfolio simulator converts a signed-share-delta trade matrix into a daily portfolio value series, charging the configured India equity cost model on every non-zero trade, and rejecting any trade that would drive cash negative or breach the short-selling policy. |
| R-11 | must | Every backtest run reports cumulative return, average daily return, standard deviation of daily returns, annualized Sharpe ratio and maximum drawdown for the strategy and for the NIFTY 50 buy-and-hold benchmark, separately for the in-sample and out-of-sample periods. |
| R-12 | must | Training and backtesting execute as background jobs; the UI shows queued, running, succeeded, failed and cancelled states, a progress percentage, and the failure reason for a failed job. |
| R-13 | must | The platform prevents look-ahead: indicator warmup is loaded before the evaluation window, signals execute with a one-bar delay, a purge gap separates training from evaluation, and a strategy whose train and backtest windows overlap is rejected. |
| R-14 | should | A user selects two or more completed runs and sees their metrics and equity curves on one comparison screen. |
| R-15 | should | Short selling is disabled by default; a strategy must set `allow_short` explicitly, and a simulator run for a strategy without it rejects any negative target position. |
| R-16 | should | Re-running a completed run with its stored seed and strategy version reproduces identical metrics to 6 decimal places. |
| R-17 | could | A user downloads a run's equity curve, trades and metrics as CSV. |
| R-18 | must | Every pluggable entity — exchange, price vendor, bar timeframe, indicator, model family, hyperparameter search method, label builder, rule operator, cost model, position sizer, metric, strategy kind, model artifact store, job type, result export format — is reached only through an abstraction plus a registry, such that adding a new member is a new file plus one registration line and no edit to any existing implementation, enforced by the layering and registry checks of S-15.4. |
| R-19 | must | An ML strategy version declares three ordered, non-overlapping periods — training, validation and test — where training and validation are stored on the version and the test window is supplied per backtest run, and a purge gap of `PURGE_TRADING_DAYS` separates training from validation and validation from test. |
| R-20 | must | Each model family selects its hyperparameters by its own search method over the validation period — a `leaf_size` sweep for decision trees, a `leaf_size x bag_count` grid for random forests, a learning-schedule search for Q-learning, none for linear regression — persisting every trial with its score and standard error, and marking one trial as the platform's recommendation. |
| R-21 | must | No model artifact is fitted from a search result until the user confirms a trial; the user may confirm the recommendation or override it with any trial of that search, and the confirmed combination is refitted on training and validation combined before the artifact is written, with the selection mode and the fitted span recorded on the model row. |

### S-2.2 Traceability table

| Requirement | Priority | Sections | Acceptance cases |
|---|---|---|---|
| R-1 | must | S-4, S-6.1, S-6.19, S-7, S-11, S-14, S-19 | AC-boot-1, AC-boot-2, AC-boot-3 |
| R-2 | must | S-6.2, S-6.3, S-6.4, S-7.3, S-8.2 | AC-ingest-1, AC-ingest-2, AC-ingest-3, AC-ingest-4 |
| R-3 | must | S-6.3, S-6.4, S-7.2 | AC-cal-1, AC-cal-2, AC-cal-3 |
| R-4 | must | S-6.5, S-8.3, S-11.3 | AC-ind-1, AC-ind-2, AC-ind-3, AC-ind-4 |
| R-5 | must | S-6.6, S-8.4 | AC-learn-1, AC-learn-2, AC-learn-3, AC-learn-4, AC-learn-5, AC-learn-6 |
| R-6 | must | S-6.8, S-7.5, S-8.5, S-12.4 | AC-tune-1, AC-tune-5, AC-tune-6, AC-tune-7, AC-ui-2 |
| R-7 | must | S-6.9, S-7.5, S-8.5, S-12.4 | AC-manual-1, AC-manual-2, AC-manual-3, AC-manual-4 |
| R-8 | must | S-6.7, S-6.10, S-6.17, S-6.24, S-7.6, S-12.5 | AC-ml-1, AC-ml-2, AC-ml-3, AC-ml-4, AC-lbl-1 |
| R-9 | must | S-6.16, S-7.5, S-7.6, S-8.5 | AC-ver-1, AC-ver-2, AC-ver-3 |
| R-10 | must | S-6.11, S-6.12, S-6.13, S-7.8 | AC-sim-1, AC-sim-2, AC-sim-3, AC-sim-4, AC-sim-5, AC-cost-1, AC-cost-2 |
| R-11 | must | S-6.14, S-6.15, S-7.7, S-8.6 | AC-met-1, AC-met-2, AC-met-3, AC-bench-1 |
| R-12 | must | S-6.18, S-7.9, S-8.7, S-9.1, S-12.6 | AC-job-1, AC-job-2, AC-job-3, AC-job-4, AC-job-5 |
| R-13 | must | S-6.5, S-6.7, S-6.11, S-6.16, S-11.5 | AC-leak-1, AC-leak-2, AC-leak-3, AC-leak-4 |
| R-14 | should | S-6.19, S-8.6, S-12.8 | AC-cmp-1, AC-cmp-2 |
| R-15 | should | S-6.13, S-11.4 | AC-short-1, AC-short-2 |
| R-16 | should | S-6.16, S-7.6 | AC-repro-1 |
| R-17 | could | S-8.6, S-12.7, S-24.16 | AC-exp-1 |
| R-19 | must | S-6.21, S-7.5, S-7.7, S-10 | AC-per-1, AC-per-2, AC-per-3, AC-per-4 |
| R-20 | must | S-6.22, S-6.23, S-7.12, S-8.8, S-11.8 | AC-hps-1, AC-hps-2, AC-hps-3, AC-hps-4, AC-hps-8 |
| R-21 | must | S-6.24, S-7.6, S-8.8, S-9.5, S-12.9 | AC-hps-5, AC-hps-6, AC-hps-7 |
| R-18 | must | S-5, S-6.0, S-24 (all), S-15.4 | AC-ext-1, AC-ext-2, AC-ext-3, AC-ext-4, AC-ext-5 |

No section exists that serves no requirement.

---

## S-3 Assumptions relied on

| ID | Assumption | Where relied on | If wrong |
|---|---|---|---|
| A-1 | **Retired at 1.2.0; the ID is not reused.** It read: "use linear regression to compute a parameter's value" means an OLS quadratic surrogate over sampled parameter values. The user deferred objective-based parameter optimization out of Phase 1 on 2026-11-29 (D-6), so the spec no longer relies on any reading of that phrase. | nothing | not applicable |
| A-2 | Yahoo Finance `yfinance.download(..., auto_adjust=True)` on `<SYMBOL>.NS` tickers is an acceptable adjusted-close source for daily NSE equity research; its `Close` column is already split- and dividend-adjusted. | S-6.2, S-7.3 | A second `PriceRepository` adapter is added behind the same abstraction; nothing else changes. |
| A-3 | The NIFTY 50 index series (`^NSEI`) traded on exactly the days the NSE cash segment was open over the supported history, so it is a sufficient trading-day calendar. | S-6.3, S-7.2 | `trading_days` is populated from an explicit holiday list instead; `TradingCalendarService`'s interface is unchanged. |
| A-4 | Phase 1 strategies trade exactly one symbol per strategy, like ML4T projects 6 and 8. Multi-symbol portfolio construction is deferred. | S-6.9, S-6.10, S-6.13, S-7.5 | `backtest_trades` and the simulator already key on symbol, so multi-symbol is additive, but the strategy schema and the UI builder would need a universe selector. |
| A-5 | One daily-bar model fit on a single symbol over at most 20 years with at most 200 bagged trees is CPU-feasible inside a single worker process in under 120 seconds, and a hyperparameter search costs `trial_count x repeat_count` such fits plus one validation backtest each — 75 fits for the random-forest grid of S-6.23.2, which S-11.8 bounds to under 20 minutes by capping the candidate lists. | S-6.17, S-6.18, S-6.22, S-11.6, S-11.8 | `JOB_TIMEOUT_SECONDS` is raised and the worker count is increased; the candidate lists in `constants/search.py` are shortened, which is configuration rather than a design change (RK-13). |
| A-6 | Short selling in Phase 1 is a research convenience, not a claim of tradability in the Indian cash segment (where delivery shorts are impossible). It is off by default and documented as modelling an intraday or derivatives proxy. | S-6.13, R-15, S-20 | The `allow_short` flag is removed and `TargetPosition` is narrowed to `{0, +1}`. |
| A-7b | The ML4T course projects at `/Users/sambhavkhajanchi/srccode/omscs/ml4t/ML4T_2026Fall/projects/` are the user's own intellectual property, so their source files may be copied into this repository verbatim or adapted without attribution constraints. | S-25 entirely | Every file marked `copy` in S-25 becomes `reimplement`; the interfaces and behavior specified here do not change. |
| A-7 | Position sizing in Phase 1 is a whole-share quantity derived from a capital fraction, with no lot-size or circuit-limit constraints, because NSE cash equities trade in single shares. | S-6.11 | `PositionSizer` gains a lot-size parameter; its interface is unchanged. |
| A-8 | The ML4T projects contain no Q-learning hyperparameter search, so the scheme in S-6.23.3 is specified here rather than ported: a grid over `alpha`, `gamma`, `radr` and `dyna` at the candidate values of S-11.8, each combination trained for `Q_LEARNING_EPOCH_BUDGET` epochs and scored by the validation objective, with a combination abandoned early when its epoch-over-epoch Q-table delta stops shrinking for `Q_LEARNING_PATIENCE_EPOCHS` epochs. | S-6.23.3, S-11.8 | `QLearningScheduleSearch` is replaced by one new file registered under the same `learner_key` (S-24.19); no other family, and nothing in S-6.22, changes. |
| A-9 | Scoring a hyperparameter trial means running the full strategy pipeline over the validation period and reading one `MetricRegistry` metric from it (`sharpe_ratio` by default), not a statistical error measure on the labels. A trading objective is what the user is selecting for, and `assess_learners`' RMSE sweep is kept as the shape of the decision-tree sweep, not as its objective. | S-6.22, S-11.8 | `ValidationScorer` reads a different metric key, which is configuration, or a label-error scorer is added as a second `ValidationScorer` implementation. |

---

## S-4 Architecture overview

Serves: R-1, R-12.

Four processes on the user's machine: Postgres, the FastAPI API process, one or more job worker processes, and the Vite-served React frontend. The API process never performs training or backtesting inline; it enqueues a job row and returns. Workers claim jobs from Postgres with `SELECT ... FOR UPDATE SKIP LOCKED`, so no Redis, no broker and no extra infrastructure is introduced.

```
┌──────────────────────────────┐
│ Browser (React + TS, :5173)  │
└───────────────┬──────────────┘
                │ HTTP/JSON  (constants/endpoints.ts)
┌───────────────▼──────────────────────────────────────────────┐
│ FastAPI API process (:8000)                                  │
│  routers/  →  services/  →  repositories/ (ABC)              │
│  enqueues jobs, never trains or backtests                    │
└───────────────┬───────────────────────────┬──────────────────┘
                │                           │
                │ SQLAlchemy                │ SQLAlchemy
┌───────────────▼───────────────────────────▼──────────────────┐
│ Postgres 16  (bars, calendar, strategies, runs, jobs, models) │
└───────────────▲───────────────────────────▲──────────────────┘
                │ FOR UPDATE SKIP LOCKED    │
┌───────────────┴──────────────┐            │
│ Job worker process(es)       │            │
│  JobWorker → handlers:       │            │
│   • MarketDataSyncService ───┼── yfinance (only outbound net)│
│   • HyperparameterSearchService           │
│       search method → TrainingDataBuilder │
│                     → ValidationScorer    │
│   • ModelFitService (after confirmation)  │
│   • BacktestOrchestrator ────┘            │
│       IndicatorService → ParameterResolver                    │
│       Strategy (manual | ml) → TradeBuilder                   │
│       PortfolioSimulator → CostModel → MetricsService         │
└──────────────────────────────────────────────────────────────┘
```

Every box in the diagram that names a plural concept (exchanges, vendors, indicators, learners, search methods, cost models, sizers, metrics, exporters, job handlers) is an abstraction with a registry, never a conditional. The complete list, with the exact steps to add a member, is S-24; the layering and registry checks that make a bypass fail CI are S-15.4. R-18 is satisfied by S-24 as a whole rather than by one component.

Layering rule, enforced by import-linter (S-15.4): `routers` → `services` → `repositories` → `models`. `services` import repository abstractions only. `domain/` (indicators, learners, simulator, metrics) is pure: it imports pandas and numpy, never SQLAlchemy, FastAPI or any repository, so every numerical component is unit-testable with in-memory frames.

Repository layout:

```
quant-platform/
  README.md
  docker-compose.yml                 # postgres only
  Makefile                           # make db, make api, make worker, make web, make test
  infra/postgres/init.sql
  backend/
    pyproject.toml                   # uv, python 3.12
    alembic.ini
    migrations/versions/*.py
    app/
      main.py                        # FastAPI app factory
      worker.py                      # job worker entry point
      config/settings.py
      constants/{errors,endpoints,market,indicators,learners,search,simulation,jobs}.py
      exceptions/*.py                # one class per file
      models/{orm,api}/*.py
      repositories/*.py
      services/*.py
      domain/{exchanges,indicators,learners,search,labeling,strategies,simulation,metrics,export}/*.py
      routers/*.py
    tests/{unit,integration,api}/
  frontend/
    package.json  vite.config.ts  tsconfig.json
    src/{components,hooks,services,types,constants,pages}/
    tests/{component,e2e}/
```

---

## S-5 Design decisions

Serves: R-1, R-5, R-6, R-10, R-12.

| Decision | Options considered | Chosen | Rationale and tradeoffs |
|---|---|---|---|
| D-1 Backtest engine shape | event-driven loop; vectorized trade-matrix simulator; wrap vectorbt/backtrader | Vectorized trade-matrix simulator generalizing `marketsimcode.compute_portvals` | User-selected. Smallest correct core, directly comparable to ML4T results, no third-party engine semantics to learn. Cost: it cannot model intrabar fills or partial fills, and a later paper/live path needs a new event loop rather than an extension (S-20 RK-1). |
| D-2 Job transport | Celery+Redis; arq+Redis; Postgres `FOR UPDATE SKIP LOCKED`; in-process `BackgroundTasks` | Postgres `FOR UPDATE SKIP LOCKED` | R-1 demands a one-command local setup; adding Redis doubles the infrastructure. `BackgroundTasks` was rejected because a long training run would block API shutdown and lose state on reload. Cost: polling latency bounded by `JOB_POLL_INTERVAL_SECONDS`. |
| D-3 Learner implementations | scikit-learn; port the ML4T learners; both behind one interface | Port the ML4T learners into `domain/learners/`, no scikit-learn | The platform's purpose includes showing the ML work; the ML4T flat-array tree, bagging and tabular Q-learner are already specified down to the split rule. Cost: no scikit-learn ecosystem (no `predict_proba`, no pipelines). Mitigated by the `Learner` protocol so a scikit-learn adapter is additive. |
| D-4 Random forest definition | separate implementation; `BagLearner(RTLearner)` | `RandomForestLearner` = `BagLearner` over `RTLearner` with bootstrap resampling | Matches the ML4T construction the user already built and validated. Cost: no per-split feature subsampling, so it is a bagged random-split tree ensemble; documented in S-6.6.5 so the name is not misleading. |
| D-5 Strategy persistence | mutable row; row + immutable versions; event log | `strategies` header row + immutable `strategy_versions` with JSONB config | R-9 and R-16 require a run to point at exactly the configuration that produced it. JSONB keeps the indicator/model/rule graph in one validated document rather than six join tables. Cost: config validation lives in Pydantic, not in the database; mitigated by a `CHECK` on `kind` and a schema-version column. |
| D-6 Parameter resolution | grid search; random search; Bayesian/`optuna`; OLS quadratic surrogate; defer optimization entirely and resolve from a manual value or the catalog default | Defer optimization out of Phase 1; a parameter takes a `manual` value or its `default` (user decision, 2026-11-29) | Every optimizer first needs an objective, a slice to measure it on and a sample budget, and each of those is a methodology choice the user wants to make after seeing hand-set results rather than before (RK-4). Cost: a user explores a parameter by re-saving a version per candidate and comparing runs, which the compare screen already supports. The seam is kept narrow and additive: `provenance` is a `Literal` that gains a member, and the optimizer is a new `ParameterTuner` registered into S-24.9. The deferred design is recorded in S-6.8d so a later phase does not re-derive it. |
| D-7 Trading calendar source | hardcoded holiday list; `pandas_market_calendars`; index series join | `^NSEI` bar dates loaded into `trading_days` | Direct analogue of the ML4T `dropna(subset=["SPY"])` alignment, with no extra dependency and no annual holiday-list maintenance. Cost: depends on A-3. |
| D-8 Cost model | flat per-order commission (ML4T); percentage impact only; itemized India charges | `CostModel` ABC with `IndiaEquityCostModel` (brokerage, STT, exchange charge, SEBI fee, stamp duty, GST, DP charge) plus `FlatCommissionCostModel` for ML4T parity checks | A flat USD commission is wrong for India. Two implementations prove the abstraction and let the platform reproduce ML4T numbers exactly in tests. Cost: rate table must be maintained; it lives in `constants/simulation.py` and is overridable per run. |
| D-9 Model artifact storage | Postgres `bytea`; filesystem path; both | Filesystem under `MODEL_ARTIFACT_DIR`, SHA-256 and path in `trained_models` | Keeps bagged-tree arrays (tens of MB) out of the row store and out of backups. Cost: database and filesystem can diverge; detected by the digest check in S-6.17 and surfaced as `ERR_MODEL_ARTIFACT_CORRUPT`. |
| D-11 Exchange support | hardcode NSE; a config block per exchange; `ExchangeAdapter` abstraction with a registry and an `exchanges` table | `ExchangeAdapter` abstraction + registry + table (S-6.0) | R-18 and the user's stated intent to add exchanges later. The adapter owns everything that differs by venue — symbol normalization, vendor symbol construction, the calendar source, the default cost model, the currency, trading days per year, the benchmark symbol and the short-selling policy — so adding BSE or an F&O segment is one new adapter file plus one registration line. Cost: one indirection on every market-data path, and an `exchange_id` on three tables that Phase 1 only ever fills with NSE. |
| D-12 Bar timeframe | assume daily everywhere; a `Timeframe` value object with a repository per timeframe | `Timeframe` value object, resolved to a `BarSeriesRepository` through `BarRepositoryRegistry` | Phase 1 supports `1d` only (user decision), but the daily assumption must not be spread across 20 modules. Every signature that reads bars takes a `Timeframe`. Intraday then adds an `intraday_bars` table and one repository implementation, with no migration of daily data and no change to the simulator or the indicator service. Cost: one parameter threaded through the read path that has exactly one legal value today. |
| D-13 Rule operators and metrics | `Literal` unions matched by `if`/`elif` | `ConditionOperator` registry and `MetricCalculator` registry | A `Literal` union plus a match statement is the exact OCP violation the standards forbid; adding `crosses_above_series` or Sortino would mean editing the evaluator and the metrics service. Cost: a registry lookup per operator evaluation, which is once per column per backtest, not per bar. |
| D-10 Indicator and learner catalogs | hardcoded in the frontend; Python registry exposed over the API | Python registry (`IndicatorRegistry`, `LearnerRegistry`) serialized to JSON Schema over the API | R-4 and R-5 require the UI to render controls without duplicating parameter metadata. Cost: one more serialization layer; it is the same `ParameterSpec` dataclass in both registries. |

| D-14 Hyperparameter search shape | one grid engine over a grid each family declares; a bespoke search class per model family; no search in Phase 1 | A bespoke `HyperparameterSearch` member per model family (user decision, 2026-11-29) | The four families do not search the same way: a decision tree is a one-dimensional `leaf_size` sweep with a standard-error band, a random forest is a two-dimensional grid with repeated runs per cell, Q-learning is a learning-schedule search with an epoch budget and an early-abandon rule, and linear regression has nothing to search. Forcing one grid walker on all four would either flatten Q-learning into a grid it does not want or push per-family special cases into the engine. Cost: the enumeration loop is written per member rather than once. Bounded by keeping the shared mechanics — fit, score, record a trial, compute the band — in the ABC and in `ValidationScorer`, so a member contributes only its own enumeration and stopping rule (S-6.22). |
| D-15 Search-to-fit handoff | one job that searches and fits the winner; one job that suspends in an `awaiting_confirmation` status until the user answers; two jobs separated by a confirmation endpoint | Two jobs, `hyperparameter_search` then `model_fit`, started by one Train action (user decision, 2026-11-29: the platform recommends, the user confirms) | R-21 requires a human decision between search and fit, and a job that waits for one is indistinguishable from a hung job under the heartbeat and stale-release logic of S-6.18, so cancel, timeout and `release_stale` would each need a special case. Two jobs keep each a pure compute unit under the existing state machine. Cost: two job rows and one extra round trip per trained model; the UI hides it behind one Train action and one Confirm action (S-12.6). |
| D-16 What the final model is fitted on | training only, leaving validation held out; refit the confirmed combination on training and validation | Refit on training and validation combined (user decision, 2026-11-29) | The artifact sees more data, which is standard practice once the hyperparameters are fixed. Cost, recorded rather than hidden: the validation score that justified the choice no longer describes the artifact being backtested, and the validation period is in-sample for it. Mitigated by storing `fitted_on` on `trained_models`, by labelling the validation run in-sample for a refitted model in the UI, and by making the validation-to-test purge gap the guard that matters (R-19, RK-12). |
| D-17 Trial objective | RMSE or classification error on the validation labels; the validation period's strategy metric | The validation period's strategy metric through `MetricRegistry`, `sharpe_ratio` by default (A-9) | A hyperparameter that lowers label error does not necessarily earn money after costs, and the user is selecting a trading configuration. Reading the objective through the registry also makes every metric registered under S-24.13 a legal search objective with no branch. Cost: one validation backtest per trial on top of the fit, which is what A-5 and RK-13 bound. |

Patterns and the SOLID concern each answers:

| Pattern | Where | Concern |
|---|---|---|
| Repository | `repositories/*` behind `BarRepository`, `StrategyRepository`, `RunRepository`, `JobRepository` ABCs | DIP: services never touch SQLAlchemy sessions |
| Adapter | `YFinancePriceRepository` adapting yfinance to `PriceSourceRepository` | DIP + OCP: a second vendor is a new file |
| Strategy | `Strategy` protocol with `ManualRuleStrategy` and `MLStrategy`; `CostModel` with two implementations; `TrainingWindowPolicy` | OCP: no `if kind == ...` chains in the orchestrator |
| Registry + Factory | `IndicatorRegistry`, `LearnerRegistry`, `StrategyFactory`, `CostModelFactory` | OCP: adding an indicator or learner touches one registration file |
| Template Method | `BaseJobHandler.run()` fixing claim → progress → finalize, with `execute()` per handler | DRY across three job types |
| Protocol (structural typing) | `Learner` with `add_evidence` / `query`, carried over from ML4T's duck-typed learners | LSP: every learner is substitutable in `MLStrategy` |
| Abstract Factory | `ExchangeAdapter` producing a calendar source, a cost model, a sizer default and a benchmark per venue | OCP: a venue is one file |
| Value Object | `Timeframe`, `TradeCost`, `PerformanceMetrics`, `ResolvedParameter` | immutability and self-validation, so no component re-checks another's output |

Every one of these registries is listed with its key space, its member contract and its registration site in S-24. No component in S-6 contains a branch on an entity key: the branch exists once, inside the registry lookup.

---

