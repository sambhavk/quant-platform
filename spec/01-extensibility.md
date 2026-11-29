# 01 — Extension Points (S-24)

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

## S-24 Extension point catalog

Serves: R-18. Supported by D-11, D-12, D-13 and the guard checks of S-15.4.

Phase 1 supports one exchange (NSE), one price vendor (Yahoo Finance), one timeframe (daily), seven indicators, four model families and two cost models. Every one of those is a *member of a registry*, never a branch in a caller. This section is the contract for adding a member.

### S-24.0 The uniform rule

Every extension point in this catalog has the same four pieces:

| Piece | Convention |
|---|---|
| Abstraction | an `ABC` or `typing.Protocol` in `app/domain/<area>/<thing>.py`, one class per file, named after the role (`CostModel`, not `Cost`) |
| Member | one new file in the same package, one class, exposing `key: str` and, where it has configurable inputs, `parameters: tuple[ParameterSpec, ...]` |
| Registry | `app/domain/<area>/<thing>_registry.py` with `register(member_or_definition)`, `get(key)`, `all()`, and a `register_builtin_<things>(registry)` module that is the single call site |
| Wiring | one line added to `register_builtin_<things>`, and nothing else |

Adding a member therefore means: write one file, add one registration line, add one unit test. It never means editing an existing implementation, a `match` statement, a `Literal` union, a database `CHECK` constraint or the frontend. Three checks enforce this rather than trusting it: the registry contract test (AC-ext-1), the no-entity-branching AST check (AC-ext-2), and the two "add a member in a test fixture and use it end to end" cases (AC-ext-3, AC-ext-4).

Two rules keep the registries honest:
- **Keys are data, not code paths.** A key is only ever a dictionary lookup. It is never interpolated into a module path, an import, a file path or SQL. This is why an unknown key is a `404`/`422`, not an import error, and why a crafted key cannot execute code (S-14).
- **A plugin key gets no database `CHECK`.** `cost_model_key`, `impact_model_key`, `position_sizer_key`, `benchmark_policy_key`, `learner_key`, `job_type`, `vendor_key` and `timeframe` are validated by their registry in the service layer. A `CHECK` there would make "add an implementation" require a migration, which is exactly what R-18 forbids. Closed domains fixed by this design (`period`, `side`, `status`, `owner_kind`, `instrument_kind`) do keep their `CHECK`, because a new value there is a reviewed design change. S-15.4's consistency check reports any stored key with no registered member.

### S-24.1 Exchange

| Field | Value |
|---|---|
| Abstraction | `app/domain/exchanges/exchange_adapter.py::ExchangeAdapter` (S-6.0) |
| Registry | `exchange_registry.py::ExchangeRegistry`, singleton `EXCHANGE_REGISTRY` |
| Phase 1 members | `NseExchangeAdapter` (`key="NSE"`) |
| Owns | symbol normalization and validation, vendor symbol construction, calendar source instrument, benchmark instrument, currency, timezone, trading days per year, supported timeframes, default cost model, whether delivery shorts are legal |
| Also needs | one row in `exchanges` (S-7.0), seeded by a migration; cost models registered for that `exchange_key` (S-24.12) |
| Catalog endpoint | `GET /api/catalog/exchanges` |
| Proof case | AC-ext-3 |

Adding BSE: write `bse_exchange_adapter.py`, register it, insert the `exchanges` row in a new migration, register a cost model for `"BSE"`. No other file changes. Adding an NSE F&O segment is the same shape with `allows_delivery_short=True` and its own cost model; it does not become an `instrument_kind` value.

### S-24.2 Price vendor

| Field | Value |
|---|---|
| Abstraction | `app/repositories/price_source_repository.py::PriceSourceRepository` (S-6.2) |
| Registry | `price_source_registry.py::PriceSourceRegistry` |
| Phase 1 members | `YFinancePriceSourceRepository` (`vendor_key="yfinance"`) |
| Contract | `vendor_key`, `supported_timeframes`, `fetch_bars(vendor_symbol, timeframe, start_date, end_date) -> DataFrame` with the exact frame shape of S-6.2 |
| Selected by | `symbols.vendor_key` |
| Catalog endpoint | `GET /api/catalog/vendors` |

A CSV or Parquet importer is a vendor whose `fetch_bars` reads a directory instead of HTTP; a broker feed is a vendor with its own credential settings. `MarketDataSyncService` is unchanged in both cases, because it resolves the vendor from the symbol row.

### S-24.3 Bar timeframe

| Field | Value |
|---|---|
| Abstraction | `app/domain/market/timeframe.py::Timeframe` + `app/repositories/bar_repository.py::BarRepository` (S-6.4) |
| Registry | `bar_repository_registry.py::BarRepositoryRegistry`, keyed by `Timeframe` |
| Phase 1 members | `Timeframe.DAILY` → `PostgresDailyBarRepository` |
| Also needs | a new table and migration for the new timeframe's bars; the vendor must declare the timeframe in `supported_timeframes`; the exchange adapter must list it in `supported_timeframes` |
| Catalog endpoint | `GET /api/catalog/timeframes` |

Intraday (D-12) adds `intraday_bars`, `PostgresIntradayBarRepository`, and `Timeframe.MINUTE_5`. Daily rows are never migrated. `IndicatorService`, `PortfolioSimulator` and `MetricsService` are untouched because every one of them already takes a `Timeframe` and reads bars through the registry, and because annualization reads `Timeframe.bars_per_year(exchange)` rather than a constant 252.

### S-24.4 Indicator

| Field | Value |
|---|---|
| Abstraction | `app/domain/indicators/indicator_definition.py::IndicatorDefinition` wrapping a pure `Callable[[Series, ...], Series]` (S-6.5) |
| Registry | `indicator_registry.py::IndicatorRegistry`, singleton `INDICATOR_REGISTRY` |
| Phase 1 members | `bollinger_percent_b`, `relative_strength_index`, `momentum`, `macd_histogram`, `percentage_price_oscillator`, `simple_moving_average_ratio`, `annualised_volatility` |
| Contract | a pure function of a price `Series` returning a `Series` on the same index, plus a `ParameterSpec` per argument with `warmup_contribution` so `IndicatorService` can compute the warmup without knowing the indicator |
| Catalog endpoint | `GET /api/catalog/indicators` |

The function is deliberately not a class: indicators are stateless. An indicator needing more than close prices (OBV, VWAP) takes a `DataFrame` instead, declared by `IndicatorDefinition.input_columns: tuple[str, ...]` defaulting to `("close",)`; `IndicatorService` already loads through `get_bar_frame`, so this is a field, not a redesign.

### S-24.5 Model family (learner)

| Field | Value |
|---|---|
| Abstraction | `app/domain/learners/learner.py::Learner` (Protocol: `add_evidence`, `query`), optionally `ConfidenceLearner` (S-6.6) |
| Registry | `learner_registry.py::LearnerRegistry` holding `LearnerDefinition(key, label, factory, parameters, requires_discretized_features, label_kind)` |
| Phase 1 members | `linear_regression`, `decision_tree`, `random_forest`, `q_learning` |
| Also needs | a `LearnerSerializer` registered in `LearnerSerializerRegistry` (S-6.17), which is the one extra obligation beyond the definition; its absence is `ERR_LEARNER_SERIALIZER_MISSING` |
| Catalog endpoint | `GET /api/catalog/learners` |
| Proof | AC-learn-6, AC-ext-1 |

Adding gradient boosting, a logistic classifier or an LSTM: write the learner, write its serializer, register both. `MLStrategy`, `TrainingDataBuilder`, `ModelFitService` and `BacktestOrchestrator` do not change, because they consume the `Learner` protocol and the definition's two flags. The one extra obligation beyond the serializer is a `HyperparameterSearch` member registered under the new `learner_key` — `NoSearchRequired` when the family has nothing worth searching (S-24.19). A scikit-learn model is wrapped by an adapter class that satisfies the same protocol (D-3), so the no-scikit-learn decision is reversible without a redesign.

### S-24.6 Label builder

| Field | Value |
|---|---|
| Abstraction | `app/domain/labeling/label_builder.py::LabelBuilder` (S-6.7) |
| Registry | `label_builder_registry.py::LabelBuilderRegistry` |
| Phase 1 members | `forward_return_quantile` (classification), `daily_return_reward` (reinforcement) |
| Contract | `build(prices, impact) -> LabelResult`, plus `label_kind` so `TrainingDataBuilder` pairs it with a compatible learner |
| Catalog endpoint | `GET /api/catalog/label-builders` |

Triple-barrier labeling, fixed-horizon sign labeling and volatility-scaled labeling are each one new file.

### S-24.7 Feature discretizer

Abstraction `app/domain/labeling/feature_discretizer.py::FeatureDiscretizer`; Phase 1 member `QuantileDiscretizer`. Required only by learners whose definition sets `requires_discretized_features` (today, `q_learning`). Equal-width and clustering discretizers are additive.

### S-24.8 Model artifact store

Abstraction `app/repositories/model_artifact_repository.py::ModelArtifactRepository`; Phase 1 member `FileSystemModelArtifactRepository`. Chosen in `build_dependencies`, not by a key in a request, because a user does not pick a storage backend per run. An object-store implementation is a drop-in replacement.

### S-24.9 Parameter tuner — declared, no Phase 1 member

| Field | Value |
|---|---|
| Abstraction | `app/domain/tuning/parameter_tuner.py::ParameterTuner` — **not written in Phase 1** |
| Registry | `parameter_tuner_registry.py::ParameterTunerRegistry` — not written in Phase 1 |
| Phase 1 members | none: objective-based parameter optimization is deferred (D-6, S-6.8d) |
| Selected by | nothing in Phase 1 |
| Catalog endpoint | none in Phase 1 |

This extension point is listed, not built, so that the deferral is visible as a decision rather than as an omission. Phase 1 writes no abstraction, no registry and no catalog endpoint for it, because an interface with no implementation and no caller is the speculative abstraction `coding-standards` forbids. What a later phase adds and why each addition is additive is enumerated in S-6.8d; the only Phase 1 obligations that keep it additive are that `ResolvedParameter.provenance` is a `Literal` rather than a boolean, and that the objective would be a `MetricRegistry` key rather than a `Literal` branch (S-24.13).

### S-24.10 Rule operator

| Field | Value |
|---|---|
| Abstraction | `app/domain/strategies/condition_operator.py::ConditionOperator` (S-6.9) |
| Registry | `condition_operator_registry.py::ConditionOperatorRegistry` |
| Phase 1 members | `gt`, `gte`, `lt`, `lte`, `crosses_above`, `crosses_below`, one file each under `app/domain/strategies/operators/` |
| Contract | `apply(series, threshold) -> Series[bool]`; `RuleEvaluator` holds no operator logic |
| Catalog endpoint | `GET /api/catalog/rule-operators` — the rule builder's operator dropdown is generated from it |

`rises_for_n_bars`, `crosses_above_column` and `within_band` are each one new file. A column-to-column operator extends `ConditionOperator` with an optional `right_column` and a second registry flag; the rule model already carries `operator` as a free key validated against the registry.

### S-24.11 Strategy kind

| Field | Value |
|---|---|
| Abstraction | `app/domain/strategies/strategy.py::Strategy` (Protocol: `target_positions`) |
| Registry | `strategy_kind_registry.py::StrategyKindRegistry` holding `StrategyKindDefinition(key, config_model, builder, requires_training)` |
| Phase 1 members | `manual`, `ml` |
| Also needs | one value added to the `strategies.kind` `CHECK` in a migration — the one place a new member does need a migration, because `kind` is a closed design domain, not a plugin key |
| Catalog endpoint | `GET /api/catalog/strategy-kinds` |

`BacktestOrchestrator`, `HyperparameterSearchService` and `ModelFitService` branch on `requires_training`, never on `kind`. A signal-file strategy or a portfolio-weights strategy is a third definition.

### S-24.12 Cost model and impact model

| Field | Value |
|---|---|
| Abstractions | `app/domain/simulation/cost_model.py::CostModel` and `impact_model.py::ImpactModel` (S-6.12) |
| Registries | `CostModelRegistry` (keyed by `key`, filtered by `exchange_keys`), `ImpactModelRegistry` |
| Phase 1 members | cost: `india_equity`, `flat_commission`; impact: `proportional` |
| Catalog endpoints | `GET /api/catalog/cost-models?exchange=NSE`, `GET /api/catalog/impact-models` |

The two are separate abstractions on purpose: brokerage and statutory charges change by venue and by broker, while market impact is a property of liquidity and order size. A size-aware impact model (S-20 RK-5) therefore drops into both cost models without touching either. An India intraday cost model and a per-broker slab model are each one new file registered for `"NSE"`.

### S-24.13 Metric

| Field | Value |
|---|---|
| Abstraction | `app/domain/metrics/metric_calculator.py::MetricCalculator` (S-6.14) |
| Registry | `metric_registry.py::MetricRegistry`, members one file each under `app/domain/metrics/calculators/` |
| Phase 1 members | `cumulative_return`, `average_daily_return`, `std_daily_return`, `sharpe_ratio`, `maximum_drawdown`, `final_value`, `trade_count` |
| Contract | `compute(MetricContext) -> float`, `higher_is_better` |
| Catalog endpoint | `GET /api/catalog/metrics` |
| Proof | AC-ext-4 |

Registering a metric makes it both a field of every run's `metrics` JSONB and a column in the comparison table, with no edit to `MetricsService`. Only the six `PROMOTED_METRIC_KEYS` have their own sortable `backtest_runs` column; sorting by a new metric additionally needs a migration adding its column and its name to that tuple, which is the deliberate cost of indexable sorting.

### S-24.14 Position sizer

Abstraction `app/domain/simulation/position_sizer.py::PositionSizer`; Phase 1 members `fixed_capital_fraction`, `fixed_shares`. Selected per run by `BacktestRequest.position_sizer_key`. A volatility-target sizer, a Kelly-fraction sizer or a lot-size-aware sizer (A-7) is one new file. `fixed_shares` exists so ML4T's `POSITION_SIZE = 1000` behaviour reproduces exactly (AC-sim-5).

### S-24.15 Benchmark policy

Abstraction `app/domain/simulation/benchmark_policy.py::BenchmarkPolicy`; Phase 1 member `buy_and_hold`. Selected per run by `BacktestRequest.benchmark_policy_key`. An equal-weight universe benchmark or a monthly-rebalanced benchmark is one new file; `BenchmarkService` takes the instrument from the exchange adapter, so a new venue's benchmark needs no policy change.

### S-24.16 Result exporter

Abstraction `app/domain/export/result_exporter.py::ResultExporter` with `key`, `media_type`, `file_extension`, `stream(dataset: ExportDataset) -> Iterator[bytes]`; registry `ResultExporterRegistry`; Phase 1 member `csv` (`CsvResultExporter`, which applies the formula-injection guard of S-14). Selected by `GET /api/runs/{id}/export?format=`. Parquet, JSON and Excel exporters are each one new file.

### S-24.17 Job type

Abstraction `app/services/job_handler.py::JobHandler`; registry `JobHandlerRegistry` keyed by `job_type`; Phase 1 members `market_data_sync`, `hyperparameter_search`, `model_fit`, `backtest`. The worker resolves the handler from the registry and holds no branch. A walk-forward sweep, a report build or — in a later phase — a paper-trading session is one new handler plus one registration line and no migration, because `jobs.job_type` carries no `CHECK` (S-24.0).

### S-24.19 Hyperparameter search method

| Field | Value |
|---|---|
| Abstraction | `app/domain/search/hyperparameter_search.py::HyperparameterSearch` (S-6.22) |
| Registry | `hyperparameter_search_registry.py::HyperparameterSearchRegistry`, keyed by `learner_key` |
| Phase 1 members | `leaf_size_sweep` (decision tree), `leaf_size_bag_count_grid` (random forest), `q_learning_schedule` (Q-learning), `none` (linear regression, the Null Object of S-6.23.4) |
| Selected by | `strategy_versions.learner_key` — the family determines its own method; a user does not choose one |
| Catalog endpoint | `GET /api/catalog/search-methods` |
| Wiring | `register_builtin_searches(registry)` in `app/domain/search/builtin_searches.py` |
| Proof | AC-hps-8 |

Keyed by `learner_key` rather than by its own key, because D-14 makes the method a property of the family: a fifth model family arrives with its own search method in the same change, and the service never asks which family it is holding. A family whose hyperparameters are not worth searching registers `NoSearchRequired` instead of being special-cased.

The two obligations a new member carries, both checked by AC-ext-1: `repeat_count >= 1`, and `enumerate_candidates` yields only keys that the family's `ParameterSpec` tuple declares — otherwise a search would produce a trial that `ModelFitService` cannot validate.

### S-24.18 Not extension points

Stated explicitly so an implementer does not build machinery that is not wanted:

| Thing | Why it is fixed |
|---|---|
| `Timeframe` legal values | an `enum`, because a timeframe is a closed set of meanings, not a plugin; the *repository per timeframe* is the extension point |
| Job status, run period (`training`, `validation`, `test`), trade side, `owner_kind`, `instrument_kind`, `selection_mode`, `fitted_on` | closed design domains with `CHECK` constraints; a new value is a reviewed design change. The period set in particular is fixed at three: a fourth period would change what every stored run means (R-19) |
| Which search method a family uses | not a user choice and not a request field: `HyperparameterSearchRegistry` is keyed by `learner_key`, so a family has exactly one method (D-14). Offering a free choice would let a user point a grid built for forests at a Q-learner |
| The confirmation gate | R-21 requires a human decision between search and fit; it is not configurable away, and no endpoint fits a trial without a confirmed `trial_id` or an explicit hyperparameter mapping (S-6.24) |
| The `Learner` protocol's two methods | changing it changes every learner; a learner needing more is wrapped by an adapter instead |
| Authentication, multi-tenancy, hosting | out of Phase 1 scope entirely (R-1); no seam is provided and none should be built speculatively (YAGNI) |
| The simulator's vectorized shape | D-1 and S-20 RK-1: a later event-driven engine is a second `simulate` implementation behind a `PortfolioSimulatorProtocol`, created at that time with the paper-trading requirements in hand, not guessed at now |
