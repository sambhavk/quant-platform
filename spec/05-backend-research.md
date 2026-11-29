# 05 — Backend: Indicators, Learners, Labeling and Parameter Resolution

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

### S-6.5 Indicator catalog and indicator service

- Serves: R-4, R-13.
- Purpose: the built-in indicator functions, their parameter metadata, and warmup-safe frame construction.
- Public interface:
  - `app.domain.indicators.indicator_functions` — pure functions of a close `pandas.Series`, each returning a `pandas.Series` on the same index:
    - `bollinger_percent_b(prices, window=20, num_std=2) -> Series` — `(price - SMA(window)) / (num_std * rolling_std(window))`, `ddof=1`.
    - `relative_strength_index(prices, window=14, smoothing="wilder") -> Series` — `smoothing="simple"` reproduces the ML4T rolling-mean form; `"wilder"` uses `ewm(alpha=1/window, adjust=False)` and is the default so values match standard charting tools.
    - `momentum(prices, window=10) -> Series` — `prices / prices.shift(window) - 1`.
    - `macd_histogram(prices, fast_span=12, slow_span=26, signal_span=9) -> Series` — all `ewm(..., adjust=False)`.
    - `percentage_price_oscillator(prices, fast_span=12, slow_span=26) -> Series` — `(EMA(fast) - EMA(slow)) / EMA(slow) * 100`.
    - `simple_moving_average_ratio(prices, window=50) -> Series` — `prices / SMA(window) - 1`.
    - `annualised_volatility(prices, window=20, trading_days_per_year=252) -> Series` — `daily_return.rolling(window).std() * sqrt(trading_days_per_year)`.
  - `app.domain.indicators.parameter_spec.ParameterSpec(name: str, label: str, kind: Literal["int","float","enum"], default: int|float|str, minimum: int|float|None, maximum: int|float|None, allowed_values: tuple[str, ...] | None, warmup_contribution: Literal["window","span","none"])`
  - `app.domain.indicators.indicator_definition.IndicatorDefinition(key: str, label: str, function: Callable[..., Series], parameters: tuple[ParameterSpec, ...], output_name: str)`; `warmup_bars(self, resolved: dict[str, int|float|str]) -> int`.
  - `app.domain.indicators.indicator_registry.IndicatorRegistry` — `register(definition)`, `get(key) -> IndicatorDefinition` (raises `UnknownIndicatorError`), `all() -> tuple[IndicatorDefinition, ...]`. Module-level singleton `INDICATOR_REGISTRY`, populated in `app.domain.indicators.builtin_indicators.register_builtin_indicators(registry)`.
  - `app.services.indicator_service.IndicatorService(bar_repository: BarRepository, registry: IndicatorRegistry, warmup_safety_multiplier: float)`
    - `build_indicator_frame(self, symbol: str, start_date: date, end_date: date, specs: tuple[ResolvedIndicatorSpec, ...]) -> pandas.DataFrame`
- Behavior of `build_indicator_frame` (the look-ahead-free construction, generalizing `build_indicator_frame(..., warmup_calendar_days=120)`):
  1. `warmup_bars = ceil(warmup_safety_multiplier * max(definition.warmup_bars(resolved) for each spec))`, floored at `MINIMUM_WARMUP_BARS`.
  2. `load_start = calendar_service.shift_trading_days(start_date, -warmup_bars)`; when the calendar cannot go back that far, raise `InsufficientWarmupError`.
  3. Load the close series from `load_start` to `end_date`, compute every indicator on the full series, assemble one frame with one column per spec named `spec.column_name`, then slice `.loc[start_date:end_date]`.
  4. Raise `IndicatorComputationError` when any column still contains a null after the slice.
- `warmup_bars` per definition: `window`-kind parameters contribute their value; `span`-kind contribute `2 * span`; MACD contributes `2 * slow_span + 2 * signal_span`.
- Errors: `UnknownIndicatorError` (`ERR_UNKNOWN_INDICATOR`), `InvalidParameterValueError` (`ERR_PARAMETER_OUT_OF_RANGE`), `InsufficientWarmupError` (`ERR_INSUFFICIENT_WARMUP`), `IndicatorComputationError` (`ERR_INDICATOR_NAN`).
- Test profile: Python microservice — unit level with in-memory series for the functions, integration level for `build_indicator_frame` against a seeded database.

### S-6.6 Learner interface and implementations

- Serves: R-5.
- Purpose: the four model families behind one substitutable interface, ported from the ML4T learners.
- Public interface:
  - `app.domain.learners.learner.Learner` (`typing.Protocol`): `add_evidence(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> None`; `query(self, points: numpy.ndarray) -> numpy.ndarray`.
  - `app.domain.learners.confidence_learner.ConfidenceLearner(Learner, Protocol)`: adds `query_with_confidence(self, points) -> tuple[numpy.ndarray, numpy.ndarray]` where the second array is in `[0, 1]`.

#### S-6.6.1 `LinearRegressionLearner`
`app.domain.learners.linear_regression_learner.LinearRegressionLearner(verbose: bool = False)`. `add_evidence` appends a ones column and solves `numpy.linalg.lstsq(rcond=None)`; `query` returns `points @ coefficients[:-1] + coefficients[-1]`. Raises `UntrainedLearnerError` when `query` precedes `add_evidence`, and `DegenerateDesignMatrixError` when `data_x` has fewer rows than columns + 1.

#### S-6.6.2 `DecisionTreeLearner`
`app.domain.learners.decision_tree_learner.DecisionTreeLearner(leaf_size: int = 5, task: Literal["regression","classification"] = "classification", verbose: bool = False)`. Flat `numpy.ndarray` tree of rows `[feature_index, split_value, left_offset, right_offset]`, leaf rows `[LEAF_MARKER, prediction, nan, nan]` with `LEAF_MARKER = -1` and relative offsets (left always `1`, right `len(left_subtree) + 1`). Split feature: the highest `|corrcoef|` against `data_y` with nulls treated as `0`, features tried in descending order until one yields a usable split. Split value: the median of the feature; when the median does not separate, the maximum value strictly below the median; otherwise the feature is unusable. Leaf prediction: `data_y.mean()` for regression, `compute_label_mode(data_y)` for classification with `TIE_BREAK_LABEL = 0`. Terminates when `rows <= leaf_size` or `data_y` is constant.

#### S-6.6.3 `RandomTreeLearner`
`app.domain.learners.random_tree_learner.RandomTreeLearner(leaf_size: int = 5, task=..., random_state: numpy.random.Generator | None = None, verbose: bool = False)`. Identical to S-6.6.2 except the split feature is drawn from `random_state.permutation(n_features)` and the split value is the midpoint of two distinct randomly drawn values of that feature. `random_state` is injected, never created from global `numpy.random`, so R-16 holds.

#### S-6.6.4 `BaggingLearner`
`app.domain.learners.bagging_learner.BaggingLearner(learner_factory: Callable[[], Learner], bags: int = 20, aggregation: Literal["mean","majority_vote"] = "majority_vote", random_state: Generator | None = None, verbose: bool = False)`. `add_evidence` trains `bags` learners on bootstrap samples of size `len(data_x)` drawn with replacement. `query` returns the mean or the per-sample label mode. `query_with_confidence` returns `(voted, (bag_predictions == voted).mean(axis=0))`. The ML4T `boost` parameter is **not** carried over: it was accepted and silently ignored there, and an unimplemented parameter is not reproduced.

#### S-6.6.5 `RandomForestLearner`
`app.domain.learners.random_forest_learner.RandomForestLearner(leaf_size: int = 5, bags: int = 50, task=..., random_state=None, verbose=False)` — a thin facade constructing `BaggingLearner(lambda: RandomTreeLearner(leaf_size, task, random_state), bags, aggregation="majority_vote", random_state=random_state)`. Documented in its docstring as a bagged random-split-tree ensemble without per-split feature subsampling (D-4).

#### S-6.6.6 `QLearningLearner`
`app.domain.learners.q_learning_learner.QLearningLearner(num_states: int = 1000, num_actions: int = 3, alpha: float = 0.2, gamma: float = 0.9, random_action_rate: float = 0.5, random_action_decay_rate: float = 0.99, dyna: int = 0, training_epochs: int = 50, convergence_tolerance: float = 1e-4, random_state: Generator | None = None, verbose: bool = False)`.
- Core: `q_table = numpy.zeros((num_states, num_actions))`; `set_state(self, state: int) -> int` chooses an action without updating; `update(self, next_state: int, reward: float) -> int` applies `Q[s,a] = (1 - alpha) * Q[s,a] + alpha * (reward + gamma * max(Q[next_state]))`, replays `dyna` uniformly sampled stored `(s, a, s', r)` tuples through the same rule, decays `random_action_rate *= random_action_decay_rate`, and returns the next action.
- `Learner` conformance: `add_evidence(data_x, data_y)` treats `data_x` as the discretized state column vector produced by S-6.7.2 and `data_y` as the per-bar reward vector, and runs `training_epochs` passes over the series, stopping early when the mean absolute change in `q_table` over an epoch is below `convergence_tolerance`. Actions map to target positions by `ACTION_TO_POSITION = (-1, 0, 1)`. `query(points)` returns `argmax(q_table[state])` mapped through `ACTION_TO_POSITION`, with `random_action_rate` forced to `0.0`.
- Errors: `InvalidStateIndexError` (`ERR_STATE_OUT_OF_RANGE`) when a state index is outside `[0, num_states)`.

#### S-6.6.7 `LearnerRegistry`
`app.domain.learners.learner_registry.LearnerRegistry` with `register(LearnerDefinition)`, `get(key)`, `all()`; `LearnerDefinition(key, label, factory: Callable[..., Learner], parameters: tuple[ParameterSpec, ...], requires_discretized_features: bool, label_kind: Literal["class","reward"])`. Registered keys: `linear_regression`, `decision_tree`, `random_forest`, `q_learning`. Populated by `register_builtin_learners(registry)`.
- Test profile: Python microservice — unit level only; every learner is pure numpy with an injected `Generator`.

### S-6.7 Labeling and feature preparation

- Serves: R-8, R-13.
- Purpose: turn a price series into supervised labels or per-bar rewards without look-ahead leaking into the evaluation window.
- Public interface:
  - `app.domain.labeling.label_builder.LabelBuilder` (ABC): `key: str`; `label_kind: Literal["class","reward"]`; `parameters: tuple[ParameterSpec, ...]`; `build(self, prices: pandas.Series, impact: float) -> LabelResult`. `app.domain.labeling.label_builder_registry.LabelBuilderRegistry` registers the built-ins and is served by `GET /api/catalog/label-builders`; a new labeling rule (triple-barrier, fixed-horizon sign, volatility-scaled) is one new file plus one registration line (S-24.6).
  - `app.domain.labeling.forward_return_label_builder.ForwardReturnLabelBuilder(forward_days: int = 10, execution_delay_days: int = 1, buy_quantile: float = 0.67, sell_quantile: float = 0.33, round_trip_trade_count: int = 2)`
    - `build(self, prices: pandas.Series, impact: float) -> LabelResult`
  - `app.models.api.label_result.LabelResult(labels: pandas.Series, buy_threshold: float, sell_threshold: float, dropped_rows: int)`
  - `app.domain.labeling.quantile_discretizer.QuantileDiscretizer(bin_count: int = 10)` — `fit(self, frame: pandas.DataFrame) -> None`, `transform(self, frame) -> pandas.Series` of mixed-radix state indices, `state_count: int`.
  - `app.domain.labeling.daily_return_reward_builder.DailyReturnRewardBuilder(execution_delay_days: int = 1)` — a `LabelBuilder` with `label_kind="reward"`, returning a `LabelResult` whose `labels` series holds per-bar rewards and whose thresholds are `0.0`.
  - `app.domain.labeling.feature_discretizer.FeatureDiscretizer` (ABC): `fit(frame) -> None`, `transform(frame) -> pandas.Series`, `state_count: int`. `QuantileDiscretizer` is the only Phase 1 implementation; an equal-width or clustering discretizer is additive (S-24.7).
- Behavior of `ForwardReturnLabelBuilder.build`:
  1. `forward_return = prices.shift(-(execution_delay_days + forward_days)) / prices.shift(-execution_delay_days) - 1`.
  2. `buy_threshold = max(forward_return.quantile(buy_quantile), round_trip_trade_count * impact)`; `sell_threshold = min(forward_return.quantile(sell_quantile), -round_trip_trade_count * impact)`.
  3. Labels: `+1` where `forward_return >= buy_threshold`, `-1` where `<= sell_threshold`, else `0`. Rows with a null forward return are dropped and counted.
  4. Raise `DegenerateLabelError` when any of the three classes is absent, or when `len(labels) < MINIMUM_TRAINING_ROWS`.
- Behavior of `QuantileDiscretizer`: `fit` stores per-column `pandas.qcut` bin edges computed on **training rows only** (`labels=False`, `duplicates="drop"`); `transform` applies the stored edges, clipping out-of-range values into the first or last bin; the state index is the mixed-radix encoding `sum(bin_i * bin_count ** i)`; `state_count = bin_count ** n_columns`. Fitting on anything other than the training slice is prevented by `TrainingService` passing the training frame and then calling `transform` on the evaluation frame.
- Errors: `DegenerateLabelError` (`ERR_DEGENERATE_LABELS`), `UnfittedDiscretizerError` (`ERR_DISCRETIZER_NOT_FITTED`).
- Test profile: Python microservice — unit level with synthetic monotone and sine price series.

### S-6.8 Parameter resolution

- Serves: R-6.
- Purpose: turn each parameter of an indicator or a learner into one concrete, validated value, and record where that value came from.
- Phase 1 resolves a parameter from a user-supplied value or from the catalog default. Deriving a value by optimizing an objective is deferred (D-6); the deferred design is S-6.8d.
- Public interface:
  - `app.models.api.parameter_choice.ParameterChoice(mode: Literal["manual"], value: int | float | str)` — `mode` is a one-member `Literal`, so a body carrying any other mode is rejected by Pydantic as `ERR_VALIDATION` naming the field rather than by a hand-written branch.
  - `app.models.api.resolved_parameter.ResolvedParameter(name: str, value: int | float | str, provenance: Literal["manual","default"])`
  - `app.services.parameter_resolver.ParameterResolver(registry_lookup: Callable[[str], tuple[ParameterSpec, ...]])`
    - `resolve(self, owner_key: str, choices: dict[str, ParameterChoice]) -> dict[str, ResolvedParameter]`
- Behavior of `resolve`, over the owner's declared parameters in `ParameterSpec` order:
  1. No choice for a parameter → `spec.default`, provenance `default`.
  2. A choice for a parameter → validate `value` against `spec.kind`, `spec.minimum`, `spec.maximum` and `spec.allowed_values`; on failure raise `InvalidParameterValueError` carrying the parameter name and the violated bound; otherwise provenance `manual`.
  3. A choice naming a parameter the owner does not declare → raise `UnknownParameterError` with that name, so a stale frontend or a hand-written body cannot silently contribute an ignored value.
  4. The returned mapping holds exactly one entry per declared parameter. A `resolved_parameters` document is therefore complete, and changing a catalog default later cannot alter the meaning of a version saved earlier (R-9).
- Dependencies, as abstractions: `registry_lookup` is a callable supplied by `build_dependencies` and backed by `IndicatorRegistry.get(...).parameters` or `LearnerRegistry.get(...).parameters`; the resolver imports neither registry, so a third parameterized entity needs no change here.
- Errors: `InvalidParameterValueError` (`ERR_PARAMETER_OUT_OF_RANGE`, 422), `UnknownParameterError` (`ERR_UNKNOWN_PARAMETER`, 422).
- Test profile: Python microservice — unit level against a fixture owner declaring one `int`, one `float` and one `enum` parameter; contract level through `POST /api/strategies`.

### S-6.8d Deferred: objective-based parameter optimization

- Serves: R-6 — records the half of it that Phase 1 does not build, and the Phase 1 obligations that keep it additive. It carries no acceptance case, because it specifies no behavior that exists; the cases that bound it are AC-tune-7 (an `"auto"` body is rejected) and AC-ext-5 (the frontend tolerates a new catalog field).
- Not built in Phase 1 (D-6). Recorded so a later phase starts from a design and so that nothing speculative is built now: `ParameterSpec` carries no `tunable` flag, there is no `ParameterSearchSpec`, no `ParameterTuner`, no `ObjectiveEvaluator`, no `parameter_tuning_runs` table and no `parameter_tuning` job type. S-24.9 holds the extension point with no Phase 1 member.
- What a later phase adds, and why each piece is additive rather than a rewrite: a `tunable: bool` field on `ParameterSpec` (a new catalog field, which AC-ext-5 already proves the frontend tolerates); an `"auto"` member on `ParameterChoice.mode` and on `ResolvedParameter.provenance`; a `ParameterTuner` implementation registered under S-24.9; an `ObjectiveEvaluator` reading its objective through `MetricRegistry`, so every metric registered under S-24.13 is a legal objective without a branch; one migration adding the tuning-run tables; one `JobHandler` registered under S-24.17.
- What that phase must decide first, in the user's own terms, because Phase 1 deliberately answers none of it: which objective is optimized, which slice of the training window it is measured on, how large a sample budget per parameter, whether parameters are tuned jointly or one at a time, and whether the chosen value is presented as authoritative or as a suggestion the user accepts (RK-4).

