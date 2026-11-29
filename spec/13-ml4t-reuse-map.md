# 13 — ML4T Reuse Map (S-25)

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

## S-25 ML4T source reuse

Serves: all. Relies on A-7b (the ML4T projects are the user's own IP, so files may be copied verbatim).

Source root: `/Users/sambhavkhajanchi/srccode/omscs/ml4t/ML4T_2026Fall`. Full inventory with exact signatures: [research/ml4t-inventory.md](research/ml4t-inventory.md).

### S-25.1 Disposition legend

| Disposition | Meaning |
|---|---|
| `copy` | copy the file, then apply only the mechanical changes listed: rename to the spec's module and class name, delete `author()` / `study_group()` / `gtid()`, replace `print` with the `structlog` logger, add type hints on public methods. The numerical logic is not touched. |
| `adapt` | the algorithm is reused, but a named behavioral change in this spec applies. The change is listed per row and is the only permitted deviation. |
| `reference` | not copied. Read it for the convention, then write the new module to this spec. |
| `drop` | not reused, with the reason. |

### S-25.2 Learners

| ML4T source | Target module (S-6.6) | Disposition | Changes |
|---|---|---|---|
| `assess_learners/LinRegLearner.py` | `app/domain/learners/linear_regression_learner.py::LinearRegressionLearner` | `copy` | add `UntrainedLearnerError` and `DegenerateDesignMatrixError` guards |
| `assess_learners/DTLearner.py` | `app/domain/learners/decision_tree_learner.py::DecisionTreeLearner` | `adapt` | merge the p8 classification variant in as `task="classification"`: leaf value `compute_label_mode` instead of `mean`, `TIE_BREAK_LABEL = 0`. Flat-array encoding, correlation-ordered feature choice and the median split rule are copied unchanged |
| `assess_learners/RTLearner.py` + `p8_strategy_evaluation/strategy_evaluation/RTLearner.py` | `app/domain/learners/random_tree_learner.py::RandomTreeLearner` | `adapt` | one class with `task`; split value is the p8 midpoint-of-two-random-values rule; `np.random` replaced by an injected `numpy.random.Generator` (required by R-16) |
| `p8_strategy_evaluation/strategy_evaluation/BagLearner.py` | `app/domain/learners/bagging_learner.py::BaggingLearner` | `adapt` | keep bootstrap sampling, `majority_vote` aggregation and `query_with_vote_agreement` (renamed `query_with_confidence`); take a `learner_factory` instead of `(learner, kwargs)`; inject the `Generator`; **drop the `boost` parameter**, which both ML4T copies accept and silently ignore |
| `assess_learners/BagLearner.py` | — | `drop` | superseded by the p8 variant, which adds vote agreement |
| `assess_learners/InsaneLearner.py` | — | `drop` | 20 outer bags over identical inputs with no outer bootstrap; it adds variance averaging and nothing else, and it is not one of the four required families (R-5) |
| `p7_qlearning_robot/qlearning_robot/QLearner.py` | `app/domain/learners/q_learning_learner.py::QLearningLearner` | `adapt` | copy the Q update, epsilon-greedy choice, Dyna replay and `rar` decay verbatim; rename `querysetstate`→`set_state` and `query`→`update`; add the `Learner` conformance layer (`add_evidence` running `training_epochs` passes with `convergence_tolerance`, `query` greedy with `rar = 0`); inject the `Generator`; add `InvalidStateIndexError` |
| — | `app/domain/learners/random_forest_learner.py::RandomForestLearner` | new | the facade of D-4 over `BaggingLearner(RandomTreeLearner)` |
| — | `app/domain/learners/serializers/*.py` | new | one `LearnerSerializer` per family (S-24.5); ML4T never persisted a model |

### S-25.3 Indicators

| ML4T source | Target (S-6.5) | Disposition | Changes |
|---|---|---|---|
| `p6_indicator_evaluations/indicators.py::bollinger_percent_b` | `indicator_functions.bollinger_percent_b` | `copy` | — |
| `…::momentum` | `indicator_functions.momentum` | `copy` | — |
| `…::macd_histogram` + `_macd_line_and_signal` | `indicator_functions.macd_histogram` | `copy` | — |
| `…::percentage_price_oscillator` | `indicator_functions.percentage_price_oscillator` | `copy` | — |
| `…::relative_strength_index` | `indicator_functions.relative_strength_index` | `adapt` | the ML4T version uses a simple rolling mean, so its values do not match standard charting tools; keep it as `smoothing="simple"` and add Wilder `ewm(alpha=1/window, adjust=False)` as the default |
| `p8_strategy_evaluation/strategy_evaluation/indicators.py::build_indicator_frame` | `IndicatorService.build_indicator_frame` | `adapt` | the warmup idea is kept exactly; the fixed `warmup_calendar_days=120` becomes a computed `warmup_bars` from each `ParameterSpec.warmup_contribution` times `WARMUP_SAFETY_MULTIPLIER`, and the warmup is taken in trading days from the stored calendar rather than calendar days |
| `…::load_prices` | — | `drop` | replaced by `BarRepository.get_close_series` (Postgres, not CSV) |
| `p6…/indicators.py::plot_*` | — | `drop` | matplotlib PNG export; the platform charts in the browser (S-12) |
| — | `simple_moving_average_ratio`, `annualised_volatility` | new | written to this spec; the volatility formula follows `investor_dashboard`'s `RealisedVolatilityCalculator` |

### S-25.4 Simulation and metrics

| ML4T source | Target | Disposition | Changes |
|---|---|---|---|
| `p8…/marketsimcode.py::compute_portvals` | `app/domain/simulation/portfolio_simulator.py::PortfolioSimulator` (S-6.13) | `adapt` | the trades-matrix form, the per-bar cash and holdings walk and the daily valuation line are copied. Added, and these are the only behavioral changes: costs come from a `CostModel` rather than `commission + abs(value) * impact` inline; `Decimal` money; the `InsufficientCashError` guard that fixes ML4T's unlimited implicit leverage; the `ShortNotAllowedError` guard (R-15, A-6); a structured `trade_log`. |
| `p5_market_simulation/marketsim/marketsim.py::compute_portvals` | — | `drop` | the order-file form duplicates the trades-matrix form and charges commission unconditionally per order row, which diverges from the p6/p8 variant. One simulator, one cost rule. |
| `p8…/marketsimcode.py` cost line | `app/domain/simulation/flat_commission_cost_model.py` | `copy` | preserved exactly as `FlatCommissionCostModel` so AC-sim-5 can reproduce recorded ML4T numbers |
| `p8…/marketsimcode.py::compute_portfolio_stats` | `app/domain/metrics/calculators/*.py` (S-6.14) | `adapt` | each metric becomes one `MetricCalculator` (S-24.13). The formulas, the dropped first return row, `ddof=1`, `rf=0` and `sqrt(252)` are preserved exactly; `252` now comes from `ExchangeAdapter.trading_days_per_year` |
| `investor_report/analysis/market_metrics.py::max_drawdown` | `app/domain/metrics/calculators/maximum_drawdown.py` | `adapt` | expressed as `(values / values.cummax() - 1).min()` |
| `p8…/marketsimcode.py::build_benchmark_trades` | `app/domain/simulation/buy_and_hold_benchmark_policy.py` (S-6.15) | `adapt` | the day-0-buy-and-hold shape is kept; the fixed 1000 shares become a `PositionSizer` call, and the instrument becomes `exchange.benchmark_symbol` (NIFTY 50) instead of the traded symbol |
| `optimize_something_project2/optimization.py` | — | `drop` | portfolio weight optimization is not a Phase 1 requirement (A-4, single-symbol strategies). Keep it in mind for the multi-symbol phase |

### S-25.5 Strategies and labeling

| ML4T source | Target | Disposition | Changes |
|---|---|---|---|
| `p8…/ManualStrategy.py::_decide_next_position` | `app/domain/strategies/manual_rule_strategy.py::ManualRuleStrategy` (S-6.9) | `adapt` | the `{-1,0,+1}` position state machine and the `shift(1)` → `diff()` trade idiom are kept. The hardcoded 8-boolean signal frame is replaced by the user-authored `RuleNode` tree, and the hardcoded thresholds (`BOLLINGER_BAND=1.0`, `MOMENTUM_THRESHOLD=0.05`, `PPO_TREND_CUTOFF=0.0`, `REENTRY_WINDOW_DAYS=3`) become rule-builder preset values in `constants/indicators.py` (S-11.3), so the shipped default rule reproduces the ML4T strategy |
| `p8…/StrategyLearner.py::add_evidence` labeling block | `app/domain/labeling/forward_return_label_builder.py` (S-6.7) | `copy` | the quantile-plus-cost-floor rule is copied exactly: `buy = max(q(0.67), 2*impact)`, `sell = min(q(0.33), -2*impact)`, forward return `shift(-(1+10)) / shift(-1) - 1` |
| `p8…/StrategyLearner.py::testPolicy` + `_filter_position_changes` | `app/domain/strategies/ml_strategy.py` (S-6.10) | `adapt` | feature matrix, confidence filter, minimum holding period, `shift(1)` and `diff()` are kept. One behavioral change, stated in S-6.10: the ML4T rule that collapses `minimum_holding_days` to 1 when costs are zero is dropped, because silently overriding one user parameter from another is hidden coupling |
| `p8…/feature_selection/information_gain/target_position_label.py` | `forward_return_label_builder` | `reference` | same rule as above, already covered |
| `p6…/TheoreticallyOptimalStrategy.py` | — | `drop` from Phase 1 | perfect-foresight upper bound; a useful future addition as a third strategy kind (S-24.11), not a requirement |
| `p8…/feature_selection/` (information gain, joint IG, redundancy, circular-shift null) | — | `drop` from Phase 1 scope, `reference` for later | strong, reusable work with no Phase 1 requirement behind it. It is the obvious Phase 2 "feature study" feature: the circular-shift null and the `IG(Y;A)+IG(Y;B)-IG(Y;A,B)` redundancy measure would be a new job type (S-24.17) and a new screen, reusing these files almost unchanged |
| `p8…/hyperparameter_search/grid_search_leaf_size_and_bags.py` | `LeafSizeBagCountGridSearch` (S-6.23.2) | `adapt` | the candidate lists `[5,8,12,20,30]` and `[20,30,50]` and `RUNS_PER_COMBINATION=5` move verbatim into `constants/search.py` (S-11.8); the nested enumeration and the per-cell repeat-and-average become `enumerate_candidates` and `repeat_count`. Changed: the score is the validation-period strategy metric rather than an in-sample measure (A-9), and the RdYlGn heatmap becomes the optional UI view of S-12.9 rather than a matplotlib file |
| `p8…/hyperparameter_search/accuracy_check_leaf_size_and_bags.py` | — | `reference` | its wider `[5,20,60,120] x [20,50,200]` sweep is the evidence for the `leaf_size=120, bags=200` defaults the p8 strategy learner uses; it informs the catalog defaults, not a search method |
| `assess_learners/testlearner.py` (`measure_rmse_across_leaf_sizes`, `find_indistinguishable_region`, `band_leaf_sizes`, `STANDARD_ERROR_MULTIPLE=3`) | `LeafSizeSweepSearch` (S-6.23.1) and the band logic of S-6.22.7 | `adapt` | the one-dimensional sweep shape, the standard-error band and the "prefer the larger leaf when indistinguishable" rule move across directly; `STANDARD_ERROR_MULTIPLE = 3.0` keeps its value and is snapshotted per search run. Changed: the objective is the validation strategy metric, not RMSE (A-9), so the sweep measures what the user is selecting for |
| Q-learning hyperparameter search | `QLearningScheduleSearch` (S-6.23.3) | nothing to reuse | ML4T tunes no Q-learning hyperparameters, so this member is specified in this spec rather than ported, and is recorded as A-8 so the guess is visible |

### S-25.6 Conventions and infrastructure

| ML4T source | Target | Disposition | Notes |
|---|---|---|---|
| `util.py::get_data` | `BarRepository` (S-6.4) | `reference` | the single-data-chokepoint idea is the core convention carried forward. The CSV directory, the `addSPY` default and `dropna(subset=["SPY"])` become Postgres, `ExchangeAdapter.calendar_source_symbol` and the `trading_days` join. The `.ffill().bfill()` order is kept exactly |
| `investor_dashboard/src/` layering (`constants/`, `models/`, `repositories/`, `services/`, `features/`, `predictors/`, `exceptions/`, one class per file, one exception per file, every magic number in a constants module citing its design-doc section) | the whole `backend/app/` layout (S-4) | `reference` | this is the architecture being generalized; it already matches `coding-standards` and the repository/abstract-base conventions used throughout this spec |
| `investor_dashboard/src/repositories/yfinance_price_repository.py` | `YFinancePriceSourceRepository` (S-6.2) | `adapt` | `auto_adjust=True`, `_align_to_common_index`, `_validate` and `MAX_LISTING_LAG_ROWS=10` carry over; `.NS` symbols and the retry/backoff policy are added |
| `investor_dashboard/src/services/walk_forward_splitter.py` | `WindowValidator` purge rule (S-6.16) | `reference` | the 20-trading-day purge at every train/test boundary is the source of `PURGE_TRADING_DAYS` (R-13); the full walk-forward splitter is a Phase 2 feature |
| `investor_dashboard/src/services/realised_volatility_calculator.py` | `annualised_volatility` indicator | `adapt` | — |
| `investor_dashboard/src/exceptions/*` | `app/exceptions/*` (S-10.1) | `reference` | one exception per file; `DataLeakageError` and `InsufficientPriceHistoryError` carry over by name |
| `grading/grading.py`, every `grade_*.py` | — | `drop` | course autograders; `grade_strategy_learner.py` additionally uses removed pandas APIs (`DataFrame.append`, `pd.np`) and does not run |
| `project1/martingale/`, `defeat_learners/`, `trading-experience/`, `investor_report/` | — | `drop` | no Phase 1 requirement. `defeat_learners/gen_data.py::best_4_dt` is worth keeping as a **test fixture generator**: its `np.digitize` bracket construction produces the step-function dataset AC-learn-2 needs |

### S-25.7 Fixtures taken from ML4T

| Fixture | Source | Used by |
|---|---|---|
| `tests/fixtures/ml4t_orders_01.csv` and its recorded portfolio values | `p5_market_simulation/orders/orders-01.csv` | AC-sim-5 (the parity case) |
| `tests/fixtures/step_function_dataset.npz` | generated by the `best_4_dt` recipe | AC-learn-2 |
| `tests/fixtures/linear_dataset.npz` | generated by the `best_4_lin_reg` recipe | AC-learn-1 |
| `tests/fixtures/sine_prices.csv` | the `SINE_FAST_NOISE` synthetic series shape | AC-manual-1, label builder unit tests |
| recorded p8 experiment-1 metrics | `research/ml4t-inventory.md` §10 | the regression reference in S-17's `PortfolioSimulator` block |

No ML4T price CSV is copied into this repository: Phase 1 reads NSE bars from Postgres, and the only US-market data retained is the two parity fixtures above.
