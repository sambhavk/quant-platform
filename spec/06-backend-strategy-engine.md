# 06 — Backend: Strategies, Simulation, Metrics and Orchestration

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

### S-6.9 Manual rule strategy

- Serves: R-7.
- Purpose: evaluate a user-authored boolean condition tree over indicator columns into a target position series.
- Public interface:
  - `app.domain.strategies.condition_operator.ConditionOperator` (ABC): `key: str`; `label: str`; `apply(self, series: pandas.Series, threshold: float) -> pandas.Series` of dtype `bool`. `ConditionOperatorRegistry` registers the Phase 1 members `gt`, `gte`, `lt`, `lte`, `crosses_above`, `crosses_below`, each one file in `app/domain/strategies/operators/`, and is served by `GET /api/catalog/rule-operators` so the UI's operator dropdown is generated, not hardcoded. A new operator (`rises_for_n_bars`, `crosses_above_column`) is one new file plus one registration line and no edit to `RuleEvaluator` (S-24.10). The request model validates `operator` against the registry's key set rather than a `Literal` union.
  - `app.models.api.rule_node.Condition(column: str, operator: str, threshold: float)`; `BooleanNode(operator: Literal["and","or","not"], children: list[RuleNode])`; `RuleNode = Condition | BooleanNode` (Pydantic discriminated union on `node_type`, maximum depth `MAX_RULE_DEPTH = 6`, maximum nodes `MAX_RULE_NODES = 40`).
  - `app.models.api.manual_rule_config.ManualRuleConfig(indicators: tuple[ResolvedIndicatorSpec, ...], long_entry: RuleNode, short_entry: RuleNode | None, exit_rule: RuleNode | None, allow_short: bool = False)`
  - `app.domain.strategies.strategy.Strategy` (Protocol): `target_positions(self, indicator_frame: pandas.DataFrame, prices: pandas.Series) -> pandas.Series` returning values in `{-1, 0, +1}` on the frame's index.
  - `app.domain.strategies.manual_rule_strategy.ManualRuleStrategy(config: ManualRuleConfig, evaluator: RuleEvaluator)`
  - `app.domain.strategies.rule_evaluator.RuleEvaluator(operator_registry: ConditionOperatorRegistry)` — `evaluate(self, node: RuleNode, frame: pandas.DataFrame) -> pandas.Series` of dtype `bool`. It contains no operator logic: it resolves `node.operator` through the registry and delegates.
  - `app.domain.strategies.strategy_factory.StrategyFactory(registry: StrategyKindRegistry)` — `create(self, version: StrategyVersion, trained_model: TrainedArtifact | None) -> Strategy`. `StrategyKindRegistry` maps `kind` (`"manual"`, `"ml"`) to a `StrategyKindDefinition(key, config_model, builder, requires_training)`. A third kind (a portfolio-weights strategy, an externally supplied signal file) is one new definition plus one registration line; the orchestrator never branches on `kind` (S-24.11).
- Behavior:
  - `GreaterThanOperator.apply` is `series > threshold`; `CrossesAboveOperator.apply` is `(series > threshold) & (series.shift(1) <= threshold)`; `CrossesBelowOperator.apply` is the mirror. The `shift(1)` is within the loaded frame, which includes warmup, so no leading null reaches the evaluation window.
  - `target_positions` walks the index once with a position state machine over `{-1, 0, +1}`, generalizing the p8 `_decide_next_position` rule: from `0`, `long_entry` → `+1`, `short_entry` → `-1` (only when `allow_short`); from `+1`, `exit_rule` or `short_entry` → `0`; from `-1`, `exit_rule` or `long_entry` → `0`. When both entry rules fire on the same bar the position stays unchanged.
  - `RuleEvaluator` raises `UnknownRuleColumnError` when a condition names a column absent from the frame, and `RuleDepthExceededError` on a tree deeper than `MAX_RULE_DEPTH`.
  - `ManualRuleStrategy` raises `ShortNotAllowedError` when `short_entry` is set and `allow_short` is false.
- Errors: `UnknownRuleColumnError` (`ERR_UNKNOWN_RULE_COLUMN`), `UnknownRuleOperatorError` (`ERR_UNKNOWN_RULE_OPERATOR`), `RuleDepthExceededError` (`ERR_RULE_TOO_DEEP`), `ShortNotAllowedError` (`ERR_SHORT_NOT_ALLOWED`).
- Test profile: Python microservice — unit level with handcrafted indicator frames covering every operator and every state transition.

### S-6.10 ML strategy

- Serves: R-8, R-13.
- Purpose: wrap a trained learner as a `Strategy`.
- Public interface:
  - `app.models.api.ml_strategy_config.MLStrategyConfig(indicators: tuple[ResolvedIndicatorSpec, ...], learner_key: str, learner_parameters: dict[str, ResolvedParameter], label: ForwardReturnLabelConfig, discretization: DiscretizationConfig | None, minimum_confidence: float = 0.0, minimum_holding_days: int = 5, allow_short: bool = False)`
  - `app.domain.strategies.ml_strategy.MLStrategy(config: MLStrategyConfig, learner: Learner, discretizer: QuantileDiscretizer | None)`
    - `target_positions(self, indicator_frame, prices) -> pandas.Series`
- Behavior:
  1. Feature matrix = `indicator_frame[[spec.column_name for spec in config.indicators]].to_numpy(dtype=float)`. No scaling: the tree learners split on raw continuous values.
  2. When `LearnerDefinition.requires_discretized_features` is true (`q_learning`), the matrix is passed through the fitted `discretizer` to a state-index column first; raise `DiscretizerRequiredError` when it is absent.
  3. `raw = learner.query_with_confidence(features)` for a `ConfidenceLearner`, else `(learner.query(features), ones)`.
  4. For a regression learner (`linear_regression`), map the predicted forward return to a position with the stored `buy_threshold` / `sell_threshold` of the training `LabelResult`; for classification learners the prediction is already in `{-1, 0, +1}`.
  5. Apply `confidence >= minimum_confidence`, else hold the previous position.
  6. Apply `minimum_holding_days`: a position change is suppressed until that many bars have elapsed since the last change. The ML4T collapse-to-1-when-costless rule is **not** reproduced; the holding period is always honoured, because silently changing a user's parameter based on another parameter is a hidden coupling.
  7. Clamp to `{0, +1}` when `allow_short` is false.
- Errors: `UntrainedLearnerError` (`ERR_LEARNER_NOT_TRAINED`), `DiscretizerRequiredError` (`ERR_DISCRETIZER_REQUIRED`), `FeatureColumnMismatchError` (`ERR_FEATURE_MISMATCH`) when the evaluation frame's columns differ in name or order from the trained feature set.
- Test profile: Python microservice — unit level with a stub `Learner` returning scripted predictions and confidences.

### S-6.11 Trade builder and position sizing

- Serves: R-10, R-13 (A-7).
- Purpose: turn a target position series into a signed-share-delta trade frame with the one-bar execution delay.
- Public interface:
  - `app.domain.simulation.position_sizer.PositionSizer` (ABC): `key: str`; `parameters: tuple[ParameterSpec, ...]`; `shares_for_position(self, position: int, price: float, capital: Decimal) -> int`. `PositionSizerRegistry` is served by `GET /api/catalog/position-sizers`; a volatility-target or fixed-share sizer is one new file plus one registration line (S-24.14).
  - `app.domain.simulation.fixed_capital_fraction_sizer.FixedCapitalFractionSizer(capital_fraction: Decimal, round_lot: int = 1)` — `key = "fixed_capital_fraction"`, implemented as `int((capital * capital_fraction) / price) // round_lot * round_lot * position`.
  - `app.domain.simulation.fixed_share_sizer.FixedShareSizer(shares: int)` — `key = "fixed_shares"`, the ML4T `POSITION_SIZE = 1000` behaviour, kept so ML4T results reproduce exactly (AC-sim-5).
  - `app.domain.simulation.trade_builder.TradeBuilder(sizer: PositionSizer, execution_delay_days: int = 1)`
    - `build(self, symbol: str, target_positions: pandas.Series, prices: pandas.Series, starting_capital: Decimal) -> pandas.DataFrame` — one column named `symbol`, index equal to `target_positions.index`, integer signed share deltas.
- Behavior: `executed = target_positions.shift(execution_delay_days).fillna(0)`; target share count per bar from the sizer priced at the **first bar of the window** so the share count is constant for a given position (matching the ML4T fixed `POSITION_SIZE` behaviour while deriving it from capital); `trades = target_shares.diff().fillna(target_shares.iloc[0])`. Raises `NonIntegralTradeError` when any resulting delta is not an integer and `ZeroPositionSizeError` when the sizer yields `0` shares for a non-zero position.
- Errors: `NonIntegralTradeError` (`ERR_NON_INTEGRAL_TRADE`), `ZeroPositionSizeError` (`ERR_ZERO_POSITION_SIZE`).
- Test profile: Python microservice — unit level; asserts that bar `0` never trades on a signal generated at bar `0`.

### S-6.12 Cost model

- Serves: R-10.
- Purpose: charge realistic India cash-segment costs per trade, and reproduce ML4T's flat-commission model for parity tests.
- Public interface:
  - `app.domain.simulation.cost_model.CostModel` (ABC): `key: str`; `exchange_keys: tuple[str, ...]`; `charge(self, side: Literal["buy","sell"], shares: int, price: float) -> TradeCost`
  - `app.models.api.trade_cost.TradeCost(brokerage: Decimal, securities_transaction_tax: Decimal, exchange_transaction_charge: Decimal, sebi_turnover_fee: Decimal, stamp_duty: Decimal, goods_and_services_tax: Decimal, depository_charge: Decimal, impact: Decimal, total: Decimal)`
  - `app.domain.simulation.india_equity_cost_model.IndiaEquityCostModel(rates: IndiaCostRates, impact_fraction: Decimal)`
  - `app.models.api.india_cost_rates.IndiaCostRates(brokerage_fraction, brokerage_cap_per_order, securities_transaction_tax_fraction, exchange_transaction_charge_fraction, sebi_turnover_fee_fraction, stamp_duty_fraction_buy, goods_and_services_tax_fraction, depository_charge_per_sell_order)` — all `Decimal`, defaults in `constants/simulation.py` (S-11.4).
  - `app.domain.simulation.flat_commission_cost_model.FlatCommissionCostModel(commission: Decimal, impact_model: ImpactModel)` — `total = commission + impact_model.charge(shares, price)`, the ML4T `marketsimcode` line.
  - `app.domain.simulation.impact_model.ImpactModel` (ABC): `key: str`; `charge(self, shares: int, price: float) -> Decimal`. `ProportionalImpactModel(impact_fraction)` is the Phase 1 member and reproduces ML4T's `abs(notional) * impact`. A size-aware or spread-aware model (the right answer for NSE mid-caps, S-20 RK-5) is one new file plus one registration line in `ImpactModelRegistry` (S-24.12), with no change to either cost model.
  - `app.domain.simulation.cost_model_registry.CostModelRegistry` — `register(CostModelDefinition(key, label, exchange_keys, config_model, builder))`, `get(key)`, `for_exchange(exchange_key) -> tuple[CostModelDefinition, ...]`, served by `GET /api/catalog/cost-models?exchange=NSE`. `app.domain.simulation.cost_model_factory.CostModelFactory(registry)` — `create(self, key: str, overrides: dict, exchange: ExchangeAdapter) -> CostModel`, raising `UnknownCostModelError` for an unregistered key and `CostModelNotAvailableForExchangeError` when `exchange.key not in definition.exchange_keys`. Adding a venue's cost model, an intraday variant or a broker's specific slab is one new file plus one registration line (S-24.12).
- Behavior of `IndiaEquityCostModel.charge`, with `turnover = shares * price`:
  - `brokerage = min(turnover * brokerage_fraction, brokerage_cap_per_order)`
  - `securities_transaction_tax = turnover * securities_transaction_tax_fraction` (both sides, delivery)
  - `exchange_transaction_charge = turnover * exchange_transaction_charge_fraction`
  - `sebi_turnover_fee = turnover * sebi_turnover_fee_fraction`
  - `stamp_duty = turnover * stamp_duty_fraction_buy` on buys only, `0` on sells
  - `goods_and_services_tax = (brokerage + exchange_transaction_charge + sebi_turnover_fee) * goods_and_services_tax_fraction`
  - `depository_charge = depository_charge_per_sell_order` on sells only
  - `impact = turnover * impact_fraction`
  - `total` is the sum, quantized to `COST_DECIMAL_PLACES = 4` with `ROUND_HALF_UP`.
  All arithmetic is `Decimal`; no float money. Raises `InvalidTradeSizeError` when `shares <= 0`.
- Errors: `InvalidTradeSizeError` (`ERR_INVALID_TRADE_SIZE`), `UnknownCostModelError` (`ERR_UNKNOWN_COST_MODEL`), `CostModelNotAvailableForExchangeError` (`ERR_COST_MODEL_NOT_FOR_EXCHANGE`).
- Test profile: Python microservice — unit level, including a parity case asserting `FlatCommissionCostModel` reproduces the ML4T experiment-1 charge line exactly.

### S-6.13 Portfolio simulator

- Serves: R-10, R-15 (A-4, A-6).
- Purpose: the vectorized core — a trade frame in, a daily portfolio value series out.
- Public interface:
  - `app.domain.simulation.portfolio_simulator.PortfolioSimulator(cost_model: CostModel, allow_short: bool, allow_negative_cash: bool = False)`
    - `simulate(self, trades: pandas.DataFrame, prices: pandas.DataFrame, starting_capital: Decimal) -> SimulationResult`
  - `app.models.api.simulation_result.SimulationResult(portfolio_value: pandas.Series, cash: pandas.Series, holdings: pandas.DataFrame, trade_log: pandas.DataFrame, total_cost: Decimal, trade_count: int)`
    - `trade_log` columns: `trade_date`, `symbol`, `side`, `shares`, `price`, `cost_total`, `cash_after`, `position_after`.
- Behavior, per bar in index order:
  1. For each symbol with a non-zero delta: `side = "buy" if delta > 0 else "sell"`; `cost = cost_model.charge(side, abs(delta), price)`.
  2. `cash_delta = -delta * price - cost.total` (a buy reduces cash by notional plus costs; a sell increases it by notional minus costs).
  3. Reject with `ShortNotAllowedError` when `allow_short` is false and the resulting position would be negative.
  4. Reject with `InsufficientCashError` when `allow_negative_cash` is false and `cash + cash_delta < 0`. This is the explicit fix for the ML4T simulator's unlimited implicit leverage.
  5. Apply the delta to holdings and cash, append a `trade_log` row.
  6. `portfolio_value[bar] = cash + (holdings * prices.loc[bar]).sum()`.
  - A rejection aborts the whole simulation; it is not skipped silently, because a skipped order would make the reported metrics describe a strategy the user did not define.
  - Costs are accumulated as `Decimal` and converted to `float` only when writing `portfolio_value`, which is float by construction.
- Errors: `ShortNotAllowedError` (`ERR_SHORT_NOT_ALLOWED`), `InsufficientCashError` (`ERR_INSUFFICIENT_CASH`), `TradePriceMissingError` (`ERR_TRADE_PRICE_MISSING`) when a trade falls on a date absent from `prices`.
- Test profile: Python microservice — unit level, including a golden-value case reproducing an ML4T `compute_portvals` result to 6 decimal places with `FlatCommissionCostModel`.

### S-6.14 Metrics service

- Serves: R-11.
- Purpose: the standard metric block, matching ML4T conventions exactly so published course results remain comparable.
- Public interface:
  - `app.domain.metrics.performance_metrics.PerformanceMetrics(cumulative_return: float, average_daily_return: float, std_daily_return: float, sharpe_ratio: float, maximum_drawdown: float, trade_count: int, final_value: float)`
  - `app.domain.metrics.metric_calculator.MetricCalculator` (ABC): `key: str`; `label: str`; `higher_is_better: bool`; `compute(self, context: MetricContext) -> float`. `MetricContext(portfolio_value: pandas.Series, daily_returns: pandas.Series, trade_count: int, trading_days_per_year: int, risk_free_rate: float)`.
  - `app.domain.metrics.metric_registry.MetricRegistry` — Phase 1 members `cumulative_return`, `average_daily_return`, `std_daily_return`, `sharpe_ratio`, `maximum_drawdown`, `final_value`, `trade_count`, one file each in `app/domain/metrics/calculators/`. Served by `GET /api/catalog/metrics`. Adding Sortino, Calmar, CAGR, win rate or turnover is one new file plus one registration line, and it becomes available as a reported metric and a comparison column at once, with no edit to `MetricsService` (S-24.13).
  - `app.domain.metrics.metrics_service.MetricsService(registry: MetricRegistry, exchange: ExchangeAdapter, risk_free_rate: float = 0.0)`
    - `compute(self, portfolio_value: pandas.Series, trade_count: int) -> PerformanceMetrics` — builds the `MetricContext` once and runs every registered calculator over it
    - `compute_drawdown_series(self, portfolio_value: pandas.Series) -> pandas.Series`
  - `PerformanceMetrics.values: Mapping[str, float]` carries every registered metric; the six named fields are typed accessors over it, so a new metric needs no change to the dataclass.
- Behavior: `daily_returns = (values / values.shift(1) - 1).iloc[1:]` (first row dropped, not zeroed); `cumulative_return = values.iloc[-1] / values.iloc[0] - 1`; `std_daily_return = daily_returns.std()` with pandas default `ddof=1`; `sharpe_ratio = sqrt(trading_days_per_year) * (average_daily_return - risk_free_rate) / std_daily_return`; `maximum_drawdown = (values / values.cummax() - 1).min()`. Raises `InsufficientSeriesLengthError` when fewer than `MINIMUM_METRIC_BARS = 2` bars are present, and returns `sharpe_ratio = 0.0` when `std_daily_return == 0.0` rather than dividing by zero.
- Errors: `InsufficientSeriesLengthError` (`ERR_SERIES_TOO_SHORT`).
- Test profile: Python microservice — unit level with analytically known series.

### S-6.15 Benchmark service

- Serves: R-11.
- Purpose: the NIFTY 50 buy-and-hold comparison, replacing ML4T's "buy 1000 shares of the symbol".
- Public interface:
  - `app.domain.simulation.benchmark_policy.BenchmarkPolicy` (ABC): `key: str`; `build_trades(self, symbol: str, trading_dates: list[date], prices: pandas.Series, starting_capital: Decimal) -> pandas.DataFrame`. `BuyAndHoldBenchmarkPolicy` is the Phase 1 member; an equal-weight-universe or monthly-rebalanced policy is one new file plus one registration line in `BenchmarkPolicyRegistry` (S-24.15).
  - `app.services.benchmark_service.BenchmarkService(bar_repository: BarRepository, sizer: PositionSizer, policy: BenchmarkPolicy, exchange: ExchangeAdapter)` — the benchmark instrument comes from `exchange.benchmark_symbol`
    - `build_benchmark_trades(self, trading_dates: list[date], starting_capital: Decimal) -> pandas.DataFrame`
    - `simulate_benchmark(self, trading_dates, starting_capital, simulator: PortfolioSimulator) -> SimulationResult`
- Behavior: buy the whole-share quantity affordable with `starting_capital * BENCHMARK_CAPITAL_FRACTION` of `benchmark_symbol` on the first trading date, never trade again. Raises `MissingBarDataError` when the benchmark symbol has no bars in the window, which is a hard failure: a run with no benchmark does not satisfy R-11.
- Errors: propagates `MissingBarDataError` (`ERR_NO_BAR_DATA`).
- Test profile: Python microservice — integration level against a seeded database.

### S-6.16 Backtest orchestrator

- Serves: R-9, R-11, R-13, R-16.
- Purpose: the single composition root for a run; the only place that knows the order of the pipeline.
- Public interface:
  - `app.services.backtest_orchestrator.BacktestOrchestrator(indicator_service, strategy_factory, trade_builder, simulator_factory, metrics_service, benchmark_service, run_repository, model_repository, calendar_service, exchange_registry, window_validator, purge_trading_days: int)`
    - `run(self, request: BacktestRequest, progress: ProgressReporter) -> BacktestRunResult`
  - `app.models.api.backtest_request.BacktestRequest(strategy_version_id: int, test_start: date, test_end: date, include_training_period: bool = True, include_validation_period: bool = True, starting_capital: Decimal, cost_model_key: str, cost_model_overrides: dict, impact_model_key: str, position_sizer_key: str, benchmark_policy_key: str, timeframe: Timeframe = Timeframe.DAILY, seed: int)` — every one of these keys is resolved through its registry, so a run records which implementation produced it and a new implementation is selectable without an API change.
- Behavior:
  1. Load the strategy version and build its `PeriodSet` from the stored training and validation dates plus the request's `test_start`/`test_end`; validate it with `WindowValidator.validate_test_window` (S-6.21), which raises `OverlappingWindowError` when the test window intersects either stored period and `InsufficientPurgeError` naming the `validation->test` boundary when the gap is too small. A manual strategy has no stored periods, so only the test window is checked and only the `test` row is produced.
  1b. Resolve the exchange adapter from the strategy's symbol, then the cost model, impact model, sizer and benchmark policy from their registries; a `PeriodRunner` is built once and reused, so the orchestrator holds no entity-kind branch.
  2. For each period present, in `ORDERED_PERIODS` order (`training`, `validation`, `test`, subject to the two `include_*` flags and to the version having those dates): build the indicator frame (S-6.5, warmup applied), instantiate the strategy from the version (loading the trained artifact for `kind == "ml"`), compute target positions, build trades, simulate, compute metrics; simulate and measure the benchmark on the same trading dates.
  3. Persist one `backtest_runs` row per period with its metrics, the equity curve into `backtest_equity_points`, and the trade log into `backtest_trades`, inside one transaction per period.
  4. Report progress at `0.1` after validation, then evenly across the periods.
  4b. The `training` and `validation` rows are in-sample for any artifact with `fitted_on = 'training_and_validation'` (D-16). The orchestrator persists the artifact's `fitted_on` alongside each row's period so the UI can label them, and it never silently omits them: hiding an in-sample result is worse than labelling it.
  5. Seed handling: `numpy.random.default_rng(request.seed)` is created here and injected into every learner and sizer; no component reads global `numpy.random` state, which is what makes R-16 hold.
- Errors: `OverlappingWindowError` (`ERR_WINDOW_OVERLAP`), `InsufficientPurgeError` (`ERR_INSUFFICIENT_PURGE`), `StrategyVersionNotFoundError` (`ERR_STRATEGY_VERSION_NOT_FOUND`), `TrainedModelMissingError` (`ERR_TRAINED_MODEL_MISSING`), plus every propagated domain error.
- Test profile: Python microservice — integration level against a real database with a seeded symbol, both periods, and one failure path per error above.

### S-6.17 Training data builder and model artifact store

- Serves: R-8, R-9, R-20.
- Purpose: turn a strategy version and a date span into fitted-ready feature and label arrays, and persist or load a model artifact. It does **not** decide hyperparameters and does not write the final artifact for an ML version: the search calls it once per trial (S-6.22) and the confirmed fit calls it once over training plus validation (S-6.24).
- Public interface:
  - `app.services.training_data_builder.TrainingDataBuilder(indicator_service, label_builder_factory, discretizer_factory, calendar_service)`
    - `build(self, version: StrategyVersion, span_start: date, span_end: date, fit_discretizer: bool) -> TrainingFrames` — returns `TrainingFrames(features: numpy.ndarray, labels: numpy.ndarray, feature_columns: tuple[str, ...], discretizer_edges: dict[str, numpy.ndarray] | None, row_count: int, dropped_row_count: int)`. `fit_discretizer=False` reuses edges supplied by the caller, which is how every trial of one search shares the edges fitted once on training rows (S-6.22.3).
  - `app.repositories.model_artifact_repository.ModelArtifactRepository` (ABC): `save(self, artifact: TrainedArtifact) -> ArtifactLocation`; `load(self, location: ArtifactLocation) -> TrainedArtifact`. Implemented by `FileSystemModelArtifactRepository(artifact_directory: Path)`; an object-store or database-blob implementation is a drop-in replacement wired in `build_dependencies` (S-24.8).
  - `app.domain.learners.learner_serializer.LearnerSerializer` (ABC): `learner_key: str`; `to_state(self, learner: Learner) -> dict[str, numpy.ndarray]`; `from_state(self, state: Mapping[str, numpy.ndarray], parameters: Mapping[str, object]) -> Learner`. One implementation per learner family, held in `LearnerSerializerRegistry`, so adding a learner does not mean editing a serialization `if` chain. This is the one piece a new learner must supply beyond its `LearnerDefinition` (S-24.5).
  - `app.models.api.trained_artifact.TrainedArtifact(learner_key: str, learner_state: dict[str, numpy.ndarray | float | int], feature_columns: tuple[str, ...], discretizer_edges: dict[str, numpy.ndarray] | None, buy_threshold: float, sell_threshold: float, trained_rows: int, format_version: int)`
- Behavior of `build`:
  1. Build the indicator frame over `[span_start, span_end]` with warmup loaded before `span_start`.
  2. Build labels (classification learners) or rewards (`q_learning`) with the version's label config; fit the `QuantileDiscretizer` on these rows when `fit_discretizer` is true and the learner requires discretized features, otherwise apply the supplied edges.
  3. Drop the trailing `forward_days` rows whose labels would read beyond `span_end`, and report the count, so a caller can assert the span it asked for is the span it got.
- Behavior of the artifact store:
  4. Serialize with `numpy.savez_compressed` to `<artifact_directory>/<strategy_version_id>/<uuid4>.npz`; compute the SHA-256 digest; insert a `trained_models` row with the path, digest, row count, label thresholds and feature columns.
  5. Mark any previous `trained_models` row for the same version `superseded_at = now()`; a version has at most one active artifact.
  6. `load` recomputes the digest and raises `ModelArtifactCorruptError` on mismatch.
  Pickle is never used: only `numpy.savez_compressed` of explicitly named arrays, so a model file cannot execute code on load.
- Errors: `TrainingFailedError` (`ERR_TRAINING_FAILED`), `ModelArtifactCorruptError` (`ERR_MODEL_ARTIFACT_CORRUPT`), `UnsupportedArtifactVersionError` (`ERR_ARTIFACT_VERSION_UNSUPPORTED`), plus propagated S-6.7 errors.
- Test profile: Python microservice — integration level against a real database and a temporary artifact directory, including a corruption case that rewrites one byte.


### S-6.21 Period set and window validation

- Serves: R-19, R-13.
- Purpose: hold the three periods of an ML strategy version as one validated value object, and be the single place that decides whether a set of windows is legal.
- Public interface:
  - `app.models.api.period_set.PeriodSet(training_start: date, training_end: date, validation_start: date, validation_end: date, test_start: date | None, test_end: date | None)` — a frozen Pydantic model; `test_start`/`test_end` are null while the version is being saved and supplied per backtest run.
  - `app.constants.market.Period` — the string constants `PERIOD_TRAINING = "training"`, `PERIOD_VALIDATION = "validation"`, `PERIOD_TEST = "test"`, and `ORDERED_PERIODS = (PERIOD_TRAINING, PERIOD_VALIDATION, PERIOD_TEST)`. This is a closed design domain, not a plugin key: it keeps its database `CHECK` (S-7.11) and is listed in S-24.18.
  - `app.services.window_validator.WindowValidator(calendar_service: TradingCalendarService, purge_trading_days: int)`
    - `validate_version_periods(self, periods: PeriodSet, exchange_key: str) -> None`
    - `validate_test_window(self, periods: PeriodSet, exchange_key: str) -> None`
- Behavior of `validate_version_periods`, in this order, so the first failure is the most specific one:
  1. Each period's start must be strictly before its end, or raise `InvertedPeriodError` naming the period.
  2. Each bound must be a stored trading day of the exchange's calendar, or raise `NonTradingDayError` naming the date and the period. The calendar is consulted rather than the weekday, because NSE holidays are not derivable from the date.
  3. `validation_start` must be at least `PURGE_TRADING_DAYS` **trading** days after `training_end`, counted on the exchange calendar, or raise `InsufficientPurgeError` naming the boundary `training->validation`.
  4. The periods must not overlap, or raise `OverlappingWindowError` naming the two periods.
  5. Each period must contain at least `MINIMUM_PERIOD_TRADING_DAYS` trading days, or raise `PeriodTooShortError`. Without this a one-bar validation period would produce a standard error of zero and make every trial look indistinguishable.
- Behavior of `validate_test_window`: the same trading-day and inversion checks on `test_start`/`test_end`, then the purge check on the boundary `validation->test`, then the non-overlap check against both stored periods. The boundary name is in the error payload, so a user reading `ERR_INSUFFICIENT_PURGE` knows which gap is too small.
- Why the purge applies at both boundaries: a `ForwardReturnLabelBuilder` with `forward_days = 10` gives the last 10 rows of any period a label computed from the next period's prices. One gap between training and test, which is what the spec had before validation existed, leaves the training-to-validation boundary leaking and so inflates every trial score equally — which is worse than inflating one, because it corrupts the comparison the search is for.
- Dependencies, as abstractions: `TradingCalendarService` only; it never reads `daily_bars`.
- Errors: `InvertedPeriodError` (`ERR_PERIOD_INVERTED`), `NonTradingDayError` (`ERR_PERIOD_NOT_TRADING_DAY`), `InsufficientPurgeError` (`ERR_INSUFFICIENT_PURGE`), `OverlappingWindowError` (`ERR_WINDOW_OVERLAP`), `PeriodTooShortError` (`ERR_PERIOD_TOO_SHORT`). Every payload carries `period` or `boundary`.
- Test profile: Python microservice — unit level against a seeded calendar fixture, one case per error and one accepting case at exactly `PURGE_TRADING_DAYS`.

### S-6.22 Hyperparameter search abstraction and service

- Serves: R-20, R-18.
- Purpose: define what a search method is, and own everything every method shares — fitting a candidate, scoring it on validation, repeating it, computing the band, persisting trials and reporting progress — so a family member contributes only its own enumeration and stopping rule (D-14).
- Public interface:
  - `app.domain.search.hyperparameter_search.HyperparameterSearch` (ABC):
    - `learner_key: str` — the family this method searches; one method per family.
    - `search_key: str` — its own identity, for display and for the trial rows.
    - `repeat_count: int` — how many fits per candidate the method wants, so a deterministic family asks for 1 and a stochastic one asks for more.
    - `enumerate_candidates(self) -> Iterator[dict[str, int | float]]` — yields hyperparameter combinations, lazily, so a method may stop early.
    - `should_abandon(self, observed: tuple[TrialResult, ...]) -> bool` — consulted after each candidate; the default returns `False`.
    - `recommend(self, trials: tuple[TrialResult, ...]) -> TrialResult` — picks the trial the platform puts forward. The default implementation returns the highest mean objective; a member overrides it when its family has a better rule.
  - `app.domain.search.hyperparameter_search_registry.HyperparameterSearchRegistry` — `register(search)`, `get(learner_key) -> HyperparameterSearch` (raises `UnknownSearchMethodError`), `all()`. Keyed by `learner_key`, so a family has exactly one method and the service never branches on which (S-24.19).
  - `app.models.api.trial_result.TrialResult(hyperparameters: dict[str, int | float], objective_values: tuple[float, ...], objective_mean: float, objective_standard_error: float, is_within_band: bool, is_recommended: bool, rank: int)`
  - `app.services.validation_scorer.ValidationScorer(period_runner: PeriodRunner, metric_registry: MetricRegistry, objective_key: str)`
    - `score(self, learner: Learner, version: StrategyVersion, periods: PeriodSet) -> float` — runs the strategy pipeline over the validation period with this fitted learner and returns the objective metric (A-9, D-17).
  - `app.services.hyperparameter_search_service.HyperparameterSearchService(search_registry, learner_registry, training_data_builder, validation_scorer, search_run_repository, random_state_factory)`
    - `run(self, strategy_version_id: int, progress: ProgressReporter, seed: int) -> SearchRunRecord`
- Behavior of `HyperparameterSearchService.run`:
  1. Load the version; raise `ValidationPeriodMissingError` when `validation_start` is null, because a search has nothing to score on without it.
  2. Resolve the method with `search_registry.get(version.learner_key)`. A family with nothing to search resolves to `NoSearchRequired` (S-6.23.4), which yields exactly one candidate — the version's resolved hyperparameters — so the caller needs no special case.
  3. Build the training and validation feature frames **once**, before the loop, through `TrainingDataBuilder` (the indicator frame, labels or rewards, and the discretizer fitted on training rows only). Every trial reuses them, so the per-trial cost is a fit plus a backtest and never a re-derivation of features. The discretizer is fitted once on training rows and reused for every trial, which is what stops a candidate from being scored against edges it helped choose.
  4. For each candidate from `enumerate_candidates`: fit `repeat_count` learners, each with `numpy.random.default_rng(seed + trial_index * repeat_count + repeat_index)`, score each with `ValidationScorer`, and build one `TrialResult` with the mean and the standard error over the repeats. A candidate whose every repeat raises is recorded with a null mean and excluded from ranking rather than failing the run.
  5. Consult `should_abandon` after each candidate; stop early when it returns true, recording how many candidates were skipped.
  6. Report progress as `completed_candidates / estimated_candidates` and check the cancel flag between candidates, so a long grid is interruptible (S-6.18).
  7. Compute the band: a trial is `is_within_band` when `objective_mean >= best_mean - STANDARD_ERROR_MULTIPLE * best_standard_error`. Rank by mean, descending.
  8. Call `recommend`, mark that trial `is_recommended`, and persist the run and every trial in one transaction.
  9. Raise `SearchDegenerateError` when no trial produced a finite objective.
- Note on what this service does **not** do: it never writes a `trained_models` row and never touches the artifact store. A search produces trials and a recommendation only; the artifact is written by S-6.24 after the user confirms (R-21, D-15).
- Dependencies, as abstractions: `HyperparameterSearchRegistry`, `LearnerRegistry`, `ValidationScorer`, `SearchRunRepository`, and a `random_state_factory` callable. It imports no concrete learner and no concrete search method.
- Errors: `ValidationPeriodMissingError` (`ERR_VALIDATION_PERIOD_REQUIRED`), `UnknownSearchMethodError` (`ERR_UNKNOWN_SEARCH_METHOD`), `SearchDegenerateError` (`ERR_SEARCH_DEGENERATE`), plus propagated S-6.7 and S-6.17 errors.
- Test profile: Python microservice — unit level with a two-candidate fake method and a scripted `ValidationScorer` (reason: a real fit plus backtest per trial would make the band and ranking assertions depend on market data rather than on the aggregation under test), integration level once with the real `LeafSizeSweepSearch` over a seeded symbol.

### S-6.23 The four search methods

Each is one file in `app/domain/search/`, registered in `register_builtin_searches(registry)`. They share no code beyond the ABC and `ValidationScorer`.

#### S-6.23.1 `leaf_size_sweep_search.py::LeafSizeSweepSearch`
- `learner_key = "decision_tree"`, `search_key = "leaf_size_sweep"`, `repeat_count = DECISION_TREE_REPEAT_COUNT`.
- `enumerate_candidates` yields `{"leaf_size": c}` for each `c` in `DECISION_TREE_LEAF_SIZE_CANDIDATES`, ascending.
- `recommend` overrides the default: among trials with `is_within_band`, return the one with the **largest** `leaf_size`. A deeper tree that scores no better than a shallower one is the more overfitted of the two, and this is the `find_indistinguishable_region` rule from the user's own `assess_learners` work (S-25.5). The default argmax is still shown in the trial table as the top-ranked row, so the user sees both and confirms one (R-21).
- `should_abandon` returns false: the sweep is short and its whole point is the shape of the curve.

#### S-6.23.2 `leaf_size_bag_count_grid_search.py::LeafSizeBagCountGridSearch`
- `learner_key = "random_forest"`, `search_key = "leaf_size_bag_count_grid"`, `repeat_count = RANDOM_FOREST_REPEAT_COUNT` (5, as in the user's `grid_search_leaf_size_and_bags.py`).
- `enumerate_candidates` yields the Cartesian product of `RANDOM_FOREST_LEAF_SIZE_CANDIDATES` and `RANDOM_FOREST_BAG_COUNT_CANDIDATES`, `leaf_size` varying fastest, so a cancelled run leaves a contiguous block of completed cells rather than a scatter.
- `recommend` keeps the default argmax of the mean, then breaks a tie on the band in favour of fewer bags and then larger leaves — the cheaper model when the scores cannot be distinguished.
- `should_abandon` returns false: a grid is reported as a whole, and an abandoned grid cannot be read as a surface.

#### S-6.23.3 `q_learning_schedule_search.py::QLearningScheduleSearch`
- `learner_key = "q_learning"`, `search_key = "q_learning_schedule"`, `repeat_count = Q_LEARNING_REPEAT_COUNT`. Specified rather than ported (A-8): ML4T has no Q-learning search.
- `enumerate_candidates` yields the product of `Q_LEARNING_ALPHA_CANDIDATES`, `Q_LEARNING_GAMMA_CANDIDATES`, `Q_LEARNING_RAR_DECAY_CANDIDATES` and `Q_LEARNING_DYNA_CANDIDATES`, ordered cheapest first — `dyna = 0` before `dyna > 0` — so the expensive replay combinations run last and a cancel or a timeout still leaves a usable table.
- Each candidate trains for at most `Q_LEARNING_EPOCH_BUDGET` epochs and stops early when the maximum absolute Q-table change per epoch has failed to shrink for `Q_LEARNING_PATIENCE_EPOCHS` consecutive epochs. The epoch count reached is recorded on the trial, because a combination that hit the budget without converging is a different result from one that converged at epoch 12.
- `should_abandon` returns true once `Q_LEARNING_MAX_TRIALS` candidates have completed, which bounds the product's growth if a candidate list is widened.
- `recommend` is the default argmax, with a tie on the band broken toward `dyna = 0`, since replay costs time and buys nothing when the scores are indistinguishable.

#### S-6.23.4 `no_search_required.py::NoSearchRequired`
- `learner_key = "linear_regression"`, `search_key = "none"`, `repeat_count = 1`.
- `enumerate_candidates` yields exactly one candidate: the version's resolved hyperparameters, unchanged. `recommend` returns that single trial.
- It exists so that `HyperparameterSearchService` and the job handler have no `if learner has no hyperparameters` branch, and so the UI's Train action behaves identically for all four families. This is the Null Object pattern, recorded in S-5.

### S-6.24 Trial confirmation and model fit

- Serves: R-21, R-8, R-9.
- Purpose: turn a confirmed trial into the one artifact that will be backtested, refitting it on training and validation combined (D-16).
- Public interface:
  - `app.services.model_fit_service.ModelFitService(training_data_builder, learner_registry, model_artifact_repository, model_repository, search_run_repository, window_validator)`
    - `fit_confirmed(self, request: ModelFitRequest, progress: ProgressReporter, seed: int) -> TrainedModelRecord`
  - `app.models.api.model_fit_request.ModelFitRequest(strategy_version_id: int, search_run_id: int | None, trial_id: int | None, hyperparameters: dict[str, int | float] | None, idempotency_key: str | None)`
- Behavior of `fit_confirmed`:
  1. Exactly one source of hyperparameters must be supplied: a `trial_id` belonging to `search_run_id`, or an explicit `hyperparameters` mapping. Neither, or both, raises `AmbiguousFitSourceError`. A `trial_id` whose `search_run_id` does not match raises `TrialNotInSearchError`.
  2. When `search_run_id` is given, its `strategy_version_id` must equal the request's, or raise `SearchRunVersionMismatchError`. This is what stops one version's search result from being fitted onto another version.
  3. Validate the explicit `hyperparameters` mapping, when that path is used, through `ParameterResolver` against the family's `ParameterSpec` tuple (S-6.8), so a hand-entered override obeys the same bounds as any other value and records provenance `manual`.
  4. Build the feature frame over `[training_start, validation_end]` as one contiguous span, with warmup before `training_start`. The discretizer is refitted on that whole span, because it is now part of the fit rather than part of the comparison.
  5. Fit one learner with the confirmed hyperparameters and `numpy.random.default_rng(seed)`.
  6. Write the artifact as in S-6.17.4, then insert a `trained_models` row additionally carrying `search_run_id`, `selected_trial_id`, `selection_mode` (`recommended` when the trial is the one the method recommended, `user_override` when it is another trial of the same search, `manual` when hyperparameters were supplied directly) and `fitted_on = 'training_and_validation'`.
  7. Supersede any previous artifact for the version, as in S-6.17.5.
- Consequence recorded here rather than left implicit: because the artifact is fitted through `validation_end`, the validation period is in-sample for it. The trial's stored `objective_mean` describes the training-only fit that the search scored, not this artifact. `fitted_on` is what lets the run detail screen label the validation run in-sample (S-12.9) and what makes the validation-to-test purge gap the guard that matters (R-19, RK-12).
- Errors: `AmbiguousFitSourceError` (`ERR_AMBIGUOUS_FIT_SOURCE`), `TrialNotInSearchError` (`ERR_TRIAL_NOT_IN_SEARCH`), `SearchRunVersionMismatchError` (`ERR_SEARCH_RUN_VERSION_MISMATCH`), `SearchRunNotFoundError` (`ERR_SEARCH_RUN_NOT_FOUND`), plus the S-6.17 artifact errors and the S-6.8 parameter errors.
- Test profile: Python microservice — integration level against a real database and a temporary artifact directory: one case confirming the recommendation, one overriding it with another trial, one supplying hyperparameters directly, and one case per error above.
