# ML4T Course Projects — Reusable Inventory

Source root: `/Users/sambhavkhajanchi/srccode/omscs/ml4t/ML4T_2026Fall`
Projects root: `<root>/projects/`
Reference date of survey: 2026-11-28. Author tag everywhere: `skhajanchi3`.

---

## 1. Shared data layer (`<root>/util.py`)

Course-mandated single entry point for price data. Never modified by projects.

```python
symbol_to_path(symbol, base_dir=None)        # base_dir = $MARKET_DATA_DIR or "../../../data/"
get_data(symbols, dates, addSPY=True, colname="Adj Close") -> pd.DataFrame
plot_data(df, title="Stock prices", xlabel="Date", ylabel="Price")
get_orders_data_file(basefilename)           # $ORDERS_DATA_DIR  or "orders/"
get_learner_data_file(basefilename)          # $LEARNER_DATA_DIR or "Data/"
get_robot_world_file(basefilename)           # $ROBOT_WORLDS_DIR or "testworlds/"
```

Conventions:
- One CSV per symbol at `<root>/data/<SYMBOL>.csv` (~1006 files). Header `Date,Open,High,Low,Close,Volume,Adj Close`; rows in **descending** date order (irrelevant after the dated join).
- `get_data` builds `pd.DataFrame(index=dates)` from a **calendar** `pd.date_range`, then left-joins each symbol on Date. SPY is prepended unless already present or `addSPY=False`.
- **Trading-day alignment = `df.dropna(subset=["SPY"])`** — calendar days SPY did not trade are dropped. This is the only holiday calendar in the codebase.
- Only `Adj Close` is read (`usecols=["Date", colname]`) and renamed to the symbol. OHLCV exists in the files but no ML4T project uses it.
- `get_data` does **not** fill NaN; every caller does `.ffill().bfill()`, in that order.
- Synthetic test symbols share the directory: `ML4T-000..ML4T-299`, `SINE_FAST`, `SINE_FAST_NOISE`, `SINE_SLOW*`; index pseudo-symbols `$SPX`, `$DJI`, `$VIX`.
- Coverage: ~2000-02-01 to 2012-09-12 (frozen course dataset).

Project-level constraints (`<root>/CLAUDE.md`): every graded test must run < 5 s; no random seed
in submitted code; every submitted module implements `author()` and `study_group()`; matplotlib
`Agg` backend, `savefig` + `close`, never `plt.show()`.

---

## 2. Metrics conventions (identical in every project)

`TRADING_DAYS_PER_YEAR = 252` is module-level in each file that needs it.

```python
daily_returns      = (values / values.shift(1) - 1).iloc[1:]      # first row dropped, not zeroed
cumulative_return  = values.iloc[-1] / values.iloc[0] - 1
average_daily_return = daily_returns.mean()
std_daily_return   = daily_returns.std()                           # pandas default ddof=1
sharpe_ratio       = sqrt(252) * average_daily_return / std_daily_return
```

- Risk-free rate is **0.0** everywhere (explicit constant `RISK_FREE_RATE = 0.0` in
  `optimization.py`; implicit elsewhere).
- Sharpe is daily-sampled, annualized by `sqrt(252)`; no excess-return subtraction except the
  `- RISK_FREE_RATE` term in project 2.
- In `optimization.py` only, `cumulative_return = portfolio_value.iloc[-1] - 1` because the
  portfolio value series is already normalized to 1.0 at day 0.
- Implementations:
  `compute_portfolio_stats(values)` in `p5_market_simulation/marketsim/marketsim.py`,
  `p6_indicator_evaluations/marketsimcode.py`,
  `p8_strategy_evaluation/strategy_evaluation/marketsimcode.py`;
  `compute_portfolio_stats(prices, allocs)` in `optimize_something_project2/optimization.py`.
- Reporting precision: `PERFORMANCE_DECIMALS = 6`, `PERFORMANCE_FLOAT_FORMAT = "%.6f"`.
- `investor_report/analysis/market_metrics.py` adds the only alternative metric set:
  `daily_log_returns`, `annualised_volatility` (log returns, `sqrt(252)`), `max_drawdown`,
  `total_return(series, start, end)`, `value_on_or_before(series, target)`.

---

## 3. project1 — `projects/project1/martingale/martingale.py`

Monte-Carlo gambling simulator; no market data. Example only of the episode-simulation +
figure-export pattern.
```python
author(); study_group(); gtid() -> int
get_spin_result(win_prob) -> bool
run_episode(win_prob) -> np.ndarray                                  # len 1001, unlimited bankroll
run_episode_with_bankroll_limit(win_prob, bankroll_limit=256) -> np.ndarray
save_plot(plot_name, plot_title, xlabel, ylabel, ...); test_code()
```
Rules: target `winnings >= 80`, cap 1000 spins, double bet after a loss, bet clamped to available
balance, result array forward-filled after termination.

---

## 4. assess_learners — `projects/assess_learners/`

Supervised-regression learner zoo. All learners share the same duck-typed interface:
`__init__(...)`, `add_evidence(data_x, data_y)`, `query(points) -> np.ndarray`,
`author()`, `study_group()`. All are numpy-only, no sklearn.

### `LinRegLearner.py` (course-provided)
```python
LinRegLearner(verbose=False)
add_evidence(data_x, data_y)      # appends ones column, np.linalg.lstsq(rcond=None)
query(points)                     # (coefs[:-1] * points).sum(axis=1) + coefs[-1]
```

### `DTLearner.py`
```python
DTLearner(leaf_size=1, verbose=False)
add_evidence(data_x, data_y); query(points); build_tree(data_x, data_y) -> np.ndarray
```
- Tree stored as a flat `np.ndarray` of rows `[feature_index, split_value, left_offset, right_offset]`.
  Leaf rows are `[-1, prediction, nan, nan]` (`LEAF_MARKER = -1`); offsets are **relative** to the
  current node, left is always `1`, right is `len(left_subtree) + 1`.
- Split feature: highest `|corrcoef(feature, y)|` (`np.corrcoef(..., rowvar=False)[-1,:-1]`,
  NaNs -> 0), features tried in descending correlation order until one yields a usable split.
- Split value: `np.median(feature_values)`; if the median does not separate, fall back to
  `max(values < median)`; else that feature is unusable.
- Leaf prediction: `data_y.mean()`. Terminate when `rows <= leaf_size` or `y` is constant.

### `RTLearner.py`
Identical structure; only `_select_split` differs: `np.random.permutation(n_features)` and the
same median split rule. `RTLearner(leaf_size=1, verbose=False)`.

### `BagLearner.py`
```python
BagLearner(learner, kwargs, bags=20, boost=False, verbose=False)
add_evidence(data_x, data_y)   # bags x bootstrap samples, n = len(data), replace=True
query(points)                  # np.mean(bag_predictions, axis=0)
```
`boost` is accepted and **ignored** (not stored, never implemented). `kwargs` is the dict passed
to each inner learner's constructor.

### `InsaneLearner.py`
```python
InsaneLearner(verbose=False)   # 20 outer bags, each a BagLearner(LinRegLearner, {}, bags=20)
```
Fixed `bag_count = inner_bag_count = 20`; 400 LinRegLearners; mean of means. No bootstrap at the
outer level (full data passed to each inner BagLearner).

### `testlearner.py` (experiment harness, 30 KB)
```python
load_dataset(file_path)                      # skips header row, CSV_DELIMITER=","
split_train_test(data, train_fraction=0.6)
compute_rmse / compute_mae / compute_max_error(actual_y, predicted_y)
evaluate_learner(learner, train_x, train_y, test_x, test_y)
build_decision_tree_learner(leaf_size); build_bagged_decision_tree_learner(leaf_size)
measure_rmse_across_leaf_sizes(dataset, build_learner, trial_count)
find_indistinguishable_region(out_of_sample_trials); band_leaf_sizes(leaf_sizes, trials)
measure_ensemble_accuracy_and_stability(dataset, learner_class)
measure_training_time(dataset, learner_class)
plot_rmse_vs_leaf_size(...); plot_learner_panels(panels, file_name); class LearnerPanel
run_rmse_experiments(dataset); run_learner_comparison(dataset); main()
```
Constants: `TRAIN_FRACTION=0.6`, `MAX_LEAF_SIZE=50`, `STANDARD_ERROR_MULTIPLE=3`,
`NODE_POPULATION_FLOOR=5`, `CHART_DPI=200`, `RESULTS_FILE_NAME="p3_results.txt"`.
Statistical convention worth reusing: **a hyperparameter is "indistinguishable from best" when its
mean out-of-sample RMSE <= best mean + 3 SE of the best mean**, and the accepted band is grown
outward from the argmin so it stays contiguous.

Datasets in `assess_learners/Data/`: `Istanbul.csv` (536 rows x 8 features, the graded one),
`simple.csv`, `3_groups.csv`, `ripple.csv`, `winequality-red/white.csv`.
`grade_learners.py` (53 KB) is the course autograder; `points.txt` = 40.0.

---

## 5. defeat_learners — `projects/defeat_learners/`

Adversarial dataset generation. `DTLearner.py` / `LinRegLearner.py` are copies.

```python
# gen_data.py
best_4_lin_reg(seed=1489683273) -> (x, y)   # NUM_ROWS=1000, 4 cols, y = x @ weights (pure linear)
best_4_dt(seed=1489683273)      -> (x, y)   # 1000 rows, 3 cols, y = sum of np.digitize bracket prices
author(); study_group()
```
`best_4_dt` builds a step function via `np.digitize(x[:, i], upper_limits, right=True)` indexing
`prices = [0, 10, 100]` per feature — a clean recipe for synthetic regime/bracket data.
`testbest4.py` compares RMSE of the two learners; `grade_best4.py` is the autograder.

---

## 6. optimize_something_project2 — `projects/optimize_something_project2/optimization.py`

Max-Sharpe long-only portfolio weights via SciPy SLSQP.

```python
optimize_portfolio(sd=dt.datetime(2008,1,1), ed=dt.datetime(2009,1,1),
                   syms=["GOOG","AAPL","GLD","XOM"], gen_plot=False)
    -> (allocs, cr, adr, sddr, sr)
find_optimal_allocations(prices: pd.DataFrame) -> np.ndarray
negative_sharpe_ratio(allocations, prices) -> float
compute_portfolio_stats(prices, allocs) -> (cr, adr, sddr, sr)
compute_portfolio_value(prices, allocs) -> pd.Series     # (prices / prices.iloc[0] * allocs).sum(axis=1)
author(); study_group(); test_code()
```
Constants: `RISK_FREE_RATE = 0.0`, bounds `[0.0, 1.0]` per asset, equality constraint
`sum(allocs) == 1.0`, `x0 = 1/n`, `OPTIMIZER_METHOD = 'SLSQP'`, `BENCHMARK_SYMBOL = 'SPY'`,
`CHART_FILE_NAME = 'Figure1.png'`. No shorting, no leverage, no transaction costs, full
reinvestment, static weights over the window. `points.txt` = 64.0.

---

## 7. p5_market_simulation — `projects/p5_market_simulation/marketsim/marketsim.py`

Order-file market simulator.

```python
compute_portvals(orders_file="./orders/orders.csv", start_val=1000000,
                 commission=9.95, impact=0.005) -> pd.DataFrame  # single column "value"
compute_portfolio_stats(values) -> (cr, adr, sddr, sr)
author(); study_group(); test_code()
```

Order file format (`orders/orders-01..12.csv`): `Date,Symbol,Order,Shares`, e.g.
`2011-01-10,AAPL,BUY,1500`. `Order` is the literal string `BUY` or `SELL`; `Shares` is always
positive. Multiple orders per date are allowed and are applied in stable-sorted file order.

Mechanics:
- Date span is taken from the **order file's own first/last index**, expanded to a calendar
  `pd.date_range`, then reduced to trading days by `get_data` (SPY join). Symbol universe =
  `orders["Symbol"].unique()`.
- Prices: `get_data(...).ffill().bfill()`.
- Cost model per order, charged unconditionally: `cash -= commission`, then
  BUY: `cash -= shares * price * (1 + impact)`; SELL: `cash += shares * price * (1 - impact)`.
  Impact is a fraction of the trade's notional and is paid on both sides.
- Holdings tracked as a `pd.Series` indexed by symbol, mutated in place; cash is a scalar float.
- Daily portfolio value = `cash + (holdings * prices_today).sum()`.
- **No leverage constraint, no margin check, no short-borrow cost, no rejection of infeasible
  orders.** Cash may go arbitrarily negative; shorting is unlimited.
- `points.txt` = 87.0; `grade_marketsim.py` (36 KB) is the autograder.

### p6/p8 variant — `marketsimcode.py` (trades-DataFrame form)
```python
compute_portvals(trades, start_val=100000, commission=0.0, impact=0.0) -> pd.DataFrame["value"]
```
`trades` is a DataFrame indexed by trading day with one column per symbol holding **signed share
deltas** (0 = no trade). Cost line is sign-agnostic:
`cash -= trade_value + abs(trade_value) * impact + commission`, so commission is charged per
non-zero trade only. Date span comes from `trades.index[0] / [-1]`.
p8 additionally provides:
```python
build_benchmark_trades(symbol, trading_dates)   # BENCHMARK_SHARES = 1000 on day 0, then nothing
compute_normalized_portvals(trades, start_val=100000, commission=0.0, impact=0.0) -> pd.Series
build_performance_table(portvals_by_name) -> pd.DataFrame  # rows: cumulative_return,
                                                           # std_daily_return, mean_daily_return, sharpe_ratio
```

---

## 8. p6_indicator_evaluations — `projects/p6_indicator_evaluations/`

### `indicators.py`
Five indicators, all pure functions of a price `pd.Series` (adjusted close), returning a Series.

| Function | Signature | Formula |
|---|---|---|
| Bollinger %B | `bollinger_percent_b(prices, window=20, num_std=2)` | `(price - SMA20) / (2 * rolling_std20)`; `+-1` = band touch |
| RSI | `relative_strength_index(prices, window=14)` | `avg_gain = diff.clip(lower=0).rolling(14).mean()`, `avg_loss = -diff.clip(upper=0).rolling(14).mean()`, `100 - 100/(1 + avg_gain/avg_loss)` (simple MA, not Wilder) |
| Momentum | `momentum(prices, window=10)` | `price[t] / price[t-10] - 1` |
| MACD histogram | `macd_histogram(prices, fast_span=12, slow_span=26, signal_span=9)` | `ewm(span, adjust=False)` fast - slow = MACD; signal = `ewm(9)` of MACD; returns `MACD - signal` |
| PPO | `percentage_price_oscillator(prices, fast_span=12, slow_span=26)` | `(EMA12 - EMA26) / EMA26 * 100` |

Helpers: `_macd_line_and_signal(prices, fast_span, slow_span, signal_span)`,
`load_prices(symbol="JPM", start_date, end_date)` (`get_data` + `ffill().bfill()`),
`run()`, plus one `plot_*` per indicator writing PNGs to `images/`.
Threshold constants (used for chart annotation / manual rules): `RSI_OVERBOUGHT=70`,
`RSI_OVERSOLD=30`, `MOMENTUM_THRESHOLD=0.15`, `PPO_TREND_FILTER=5`, `PPO_CASH_BAND=0.5`.
All EMAs use `adjust=False` (recursive form). Rolling std is pandas default `ddof=1`.

### `TheoreticallyOptimalStrategy.py`
```python
testPolicy(symbol="AAPL", sd=dt.datetime(2010,1,1), ed=dt.datetime(2011,12,31), sv=100000)
    -> pd.DataFrame   # single column = symbol, signed share deltas
```
`MAX_POSITION = 1000`. Perfect foresight one day ahead: target `+1000` if tomorrow > today,
`-1000` if tomorrow < today, hold otherwise; emits `target - current` as the trade.

### `testproject.py`
Driver. `SYMBOL="JPM"`, `2008-01-01..2009-12-31`, `START_VALUE=100000`,
`BENCHMARK_SHARES=1000` (buy-and-hold 1000 JPM from day 0), zero commission/impact.
Writes `p6_results.txt` and `images/tos_vs_benchmark.png`. Reported result: TOS cumulative return
5.7861 vs benchmark 0.0123.

---

## 9. p7_qlearning_robot — `projects/p7_qlearning_robot/qlearning_robot/QLearner.py`

Tabular Q-learning with Dyna-Q.

```python
QLearner(num_states=100, num_actions=4, alpha=0.2, gamma=0.9,
         rar=0.5, radr=0.99, dyna=0, verbose=False)
querysetstate(s: int) -> int          # choose action, set self.s/self.a, NO Q update, NO rar decay
query(s_prime: int, r: float) -> int  # Q update, optional Dyna replay, choose action, rar *= radr
author(); study_group()
```
Internals: `self.q_table = np.zeros((num_states, num_actions))`; epsilon-greedy via
`rand.random() < self.rar` -> `rand.randint(0, num_actions-1)`, else `np.argmax(q_table[state])`.
Update rule (explicit convex form):
`Q[s,a] = (1-alpha)*Q[s,a] + alpha*(r + gamma * max(Q[s']))`.
Dyna: every real step appends `(s, a, s', r)` to `self.experiences` (an unbounded list) and then
replays `dyna` uniformly sampled stored tuples through the same update — experience replay, not a
learned model. `rar` decays only in `query`.

Worlds: `testworlds/world01..10.csv`, 10x10 grids of integers (`0` free, `3` marks a cell);
loaded through `util.get_robot_world_file`. `testqlearner.py` is the navigation harness,
`grade_robot_qlearning.py` the autograder.

---

## 10. p8_strategy_evaluation — `projects/p8_strategy_evaluation/`

### `strategy_evaluation/indicators.py` (3-indicator subset of p6)
```python
bollinger_percent_b(prices, window=20, num_std=2)
momentum(prices, window=10)
percentage_price_oscillator(prices, fast_span=12, slow_span=26)
load_prices(symbol="JPM", start_date, end_date)
build_indicator_frame(symbol, sd, ed, warmup_calendar_days=120) -> pd.DataFrame
```
`build_indicator_frame` loads prices from `sd - 120 calendar days` so the rolling/EMA windows are
warm, concatenates with `keys=["price","bollinger","momentum","ppo"]`, then slices `.loc[sd:ed]`.
This is the whole look-back-warmup convention — no NaN dropping needed afterwards.

### `strategy_evaluation/RTLearner.py` (classification variant)
```python
RTLearner(leaf_size=5, verbose=False)        # LEAF_SIZE = 5 default
compute_label_mode(labels) -> float          # module-level; ties -> TIE_BREAK_LABEL = 0
```
Differences from the regression RTLearner: leaf value is `compute_label_mode(data_y)` not the mean;
split value is the **midpoint of two randomly drawn distinct feature values**
(`(first + second) / 2`), not the median.

### `strategy_evaluation/BagLearner.py`
```python
BagLearner(learner, kwargs, bags=20, boost=False, verbose=False)
query(points) -> np.ndarray
query_with_vote_agreement(points) -> (voted_labels, vote_agreement)
```
Aggregation is a **majority vote** (`compute_label_mode` along the bag axis) and
`vote_agreement = (bag_predictions == voted_labels).mean(axis=0)` — a per-sample confidence in
[0, 1] used downstream as a trade filter. `boost` ignored.

### `strategy_evaluation/ManualStrategy.py`
```python
class ManualStrategy:
    __init__(self, verbose=False, impact=0.0, commission=0.0)
    testPolicy(self, symbol="JPM", sd=dt.datetime(2008,1,1), ed=dt.datetime(2009,12,31),
               sv=100000) -> pd.DataFrame
    save_performance_chart(self, symbol, sd, ed, sv, period_label, chart_path) -> None
    author(); study_group()
```
Constants: `BOLLINGER_BAND=1.0`, `BOLLINGER_MEAN=0.0`, `REENTRY_WINDOW_DAYS=3`,
`MOMENTUM_THRESHOLD=0.05`, `PPO_TREND_CUTOFF=0.0`, `POSITION_SIZE=1000`, `EXECUTION_DELAY_DAYS=1`.
`_build_signal_frame` derives 8 booleans: `reentry_from_above` / `reentry_from_below` (a %B band
crossing back toward the mean within 3 days, via `crossings.rolling(3, min_periods=1).max()`),
`uptrend_fading` / `downtrend_fading` (PPO above/below 0 and turning), `stretched_up` /
`stretched_down` (|momentum| > 0.05), `at_or_below_mean` / `at_or_above_mean` (%B vs 0).
`_decide_next_position(signals, current_position)` is a pure state machine over `{-1,0,+1}`: short
on faded-uptrend reentry + stretched up, long on the mirror, else exit to cash on an opposing setup
or a %B mean touch. Positions are `shift(1)` (one-day execution delay), `* 1000`, then
`target_positions.diff().fillna(first_value)` -> trades.

### `strategy_evaluation/StrategyLearner.py`
```python
class StrategyLearner:
    __init__(self, verbose=False, impact=0.0, commission=0.0,
             leaf_size=120, bag_count=200,
             minimum_vote_agreement=0.0, minimum_holding_days=5)
    add_evidence(self, symbol="IBM", sd=dt.datetime(2008,1,1), ed=dt.datetime(2009,1,1), sv=10000)
    testPolicy(self, symbol="IBM", sd=dt.datetime(2009,1,1), ed=dt.datetime(2010,1,1), sv=10000)
        -> pd.DataFrame
    author(); study_group()
```
Constants: `FEATURE_COLUMNS = ["bollinger","momentum","ppo"]`, `FORWARD_RETURN_DAYS=10`,
`EXECUTION_DELAY_DAYS=1`, `BUY_QUANTILE=0.67`, `SELL_QUANTILE=0.33`,
`IMPACT_THRESHOLD_MULTIPLIER=2`, `LEAF_SIZE=120`, `BAG_COUNT=200`,
`MINIMUM_HOLDING_DAYS=5`, `COST_FREE_HOLDING_DAYS=1`, `POSITION_SIZE=1000`.

- Features: the 3 indicator columns as a raw float matrix. **No discretization, no scaling** —
  the random tree splits on continuous values directly.
- Labels (3-class, `{-1, 0, +1}`): forward return
  `price.shift(-(1+10)) / price.shift(-1) - 1` (entry one day after the signal, exit 10 days
  later). Thresholds are quantiles of the training returns, floored by cost:
  `buy = max(quantile(0.67), 2*impact)`, `sell = min(quantile(0.33), -2*impact)`.
  Rows with no forward return are dropped.
- Model: `BagLearner(RTLearner, {"leaf_size": leaf_size}, bags=bag_count)`.
- Inference: `query_with_vote_agreement`, then `_filter_position_changes` enforces
  `agreement >= minimum_vote_agreement` and a minimum holding period before any position change
  (`minimum_holding_days` collapses to 1 when `impact == 0 and commission == 0`). Then
  `* 1000`, `shift(1)`, `.diff()` -> trades.
- Net holdings are constrained to `{-1000, 0, +1000}` by construction; legal trade values
  `{0, +-1000, +-2000}`.

### Experiments
`experiment1.py` — ManualStrategy vs StrategyLearner vs benchmark on JPM,
`COMMISSION=9.95`, `IMPACT=0.005`, `sv=100000`; train in-sample 2008-01-01..2009-12-31, evaluate
both in-sample and out-of-sample 2010-01-01..2011-12-31. Writes
`images/experiment1_performance.csv` + two PNGs. Recorded results:

| strategy | period | cum ret | std daily | mean daily | Sharpe |
|---|---|---|---|---|---|
| Benchmark | in | 0.012325 | 0.017041 | 0.000169 | 0.157205 |
| Manual | in | 0.195511 | 0.007439 | 0.000382 | 0.815050 |
| StrategyLearner | in | 0.256604 | 0.010725 | 0.000511 | 0.755982 |
| Benchmark | out | -0.083579 | 0.008500 | -0.000137 | -0.256657 |
| Manual | out | -0.066689 | 0.002771 | -0.000133 | -0.764081 |
| StrategyLearner | out | -0.015311 | 0.006561 | -0.000009 | -0.022226 |

`experiment2.py` — impact sensitivity, in-sample only, `COMMISSION=0.0`,
`IMPACT_VALUES=[0.0, 0.005, 0.01, 0.02, 0.04]`, `RUNS_PER_IMPACT=5`, retrained per trial.
Metrics: `trade_count` (days with a non-zero order) and `cumulative_return`, aggregated
mean +- std, error-bar charts. Trade count falls 103.6 -> 6.8 as impact rises 0 -> 0.04.

`testproject.py` — single entry point; `np.random.seed(GT_ID = 904310377)` then runs the manual
strategy tables, experiment 1 and experiment 2.

### Feature selection (`p8_strategy_evaluation/feature_selection/`) — reusable and general
`information_gain/information_gain.py`:
```python
compute_entropy(labels)                                    # -sum p log2 p
discretize_into_quantile_bins(feature, bin_count)          # pd.qcut(labels=False, duplicates="drop")
compute_conditional_entropy(feature_bins, labels)
compute_information_gain_from_bins(feature_bins, labels)
compute_information_gain(feature, labels, bin_count)
generate_circularly_shifted_labels(labels, minimum_shift)  # np.roll, preserves autocorrelation
compute_circular_shift_null(feature, labels, bin_count, minimum_shift)
    -> (null_percentile_gain, p_value)     # NULL_PERCENTILE = 95, p = (#>=obs + 1)/(n + 1)
```
`information_gain/target_position_label.py`: `build_target_position_labels(prices, impact,
forward_days=10)` with `SELL_QUANTILE=1/3`, `BUY_QUANTILE=2/3`, `ROUND_TRIP_TRADE_COUNT=2`
(minimum edge = `2 * impact`) — the same labeling rule as StrategyLearner, exposed standalone.
`subset_selection/joint_information_gain.py`: `combine_features_into_joint_cells(frame, bin_count)`
(mixed-radix cell id), `compute_joint_information_gain_circular_shift_null(...)` returning
`(observed, null_mean, null_percentile, p_value)` where **null_mean is the plug-in bias estimate,
so the debiased gain is observed - null_mean**.
`redundancy_check/label_redundancy.py`: `compute_label_redundancy_from_bins(a, b, labels, bins)`
= `IG(Y;A) + IG(Y;B) - IG(Y;A,B)` (positive = shared info, negative = synergy), with the same
circular-shift null. Rank scripts write per-symbol and summary CSVs alongside.

### Hyperparameter search (`p8_strategy_evaluation/hyperparameter_search/`)
Protocol used by every script: train 2008-01-01..2008-12-31, **validate 2009-01-01..2009-12-31**
(an inner split of the in-sample window), `COMMISSION=9.95`, `IMPACT=0.005`, N repeat runs per
cell, report mean/std/min of validation cumulative return and trade count.
- `grid_search_leaf_size_and_bags.py`: `LEAF_SIZE_CANDIDATES=[5,8,12,20,30]`,
  `BAG_COUNT_CANDIDATES=[20,30,50]`, `RUNS_PER_COMBINATION=5`, RdYlGn heatmap; `--output-tag`
  CLI arg writes `grid_search_<tag>_runs.csv` + `_summary.csv` (tags: coarse, focused, extended,
  delayed).
- `accuracy_check_leaf_size_and_bags.py`: `LEAF_SIZES=[5,20,60,120]`, `BAG_COUNTS=[20,50,200]`,
  10 runs, label-accuracy rather than return.
- `minimum_holding_days_search.py`: `HOLDING_DAYS_CANDIDATES=[1,3,5,10,15]`, 10 runs — produced
  the chosen `MINIMUM_HOLDING_DAYS=5` (validation return mean 0.1395 vs -0.0665 at 1 day).
- `vote_agreement_search.py`: `AGREEMENT_CANDIDATES=[0.0,0.5,0.6,0.7,0.8,0.9]` — chosen 0.0.
- `in_sample_run_variance.py`, `prediction_stability.py`: repeat-run dispersion checks.

---

## 11. trading-experience — `projects/trading-experience/`

Contains only `Trading Experience Project.pdf`. **No code.**

---

## 12. investor_dashboard — `projects/investor_dashboard/`

A full layered Python project (not a course template): `src/{constants,models,repositories,
services,features,predictors,baselines,dashboard,exceptions}`, `scripts/` entry points,
`app.py` (Dash/Plotly), `docs/01..08` design docs, `report/`. This is the closest existing
model for the platform's architecture. Problem: 20-day-ahead elevated-volatility classification
for an 8-stock equal-weight portfolio.

Architecture conventions worth copying wholesale: one class per file named after the file;
abstract bases `PriceRepository`, `FeatureBlockBuilder`, `BaselinePredictor`,
`ElevatedVolatilityPredictor`, `TrainingWindowPolicy`; all magic numbers in `src/constants/*.py`
(`data, features, periods, target, evaluation, model, portfolio, baselines, dashboard,
diagnostics, lockbox, errors`), each docstring citing the design-doc section that fixes the value;
one exception class per file in `src/exceptions/` (`DataLeakageError`,
`InsufficientPriceHistoryError`, `LockboxAccessError`, `NotALockboxPeriodError`,
`PriceDownloadError`, `InvalidPortfolioWeightsError`, ...).

Data layer: `PriceRepository.get_daily_bars(...)` -> `DailyBars` model;
`YFinancePriceRepository` (yfinance, `auto_adjust=True`, so `Close` **is** adjusted close;
`_align_to_common_index`, `_validate`, `MAX_LISTING_LAG_ROWS=10`);
`CachedPriceRepository(source, cache_directory)` writes one parquet per OHLCV field under
`data_cache/bars.../`; `ModellingDatasetRepository.load_development_rows() /
load_lockbox_rows(period_name)`; `DashboardArtifactRepository.read/write` with a
`_require_development_only` guard.

Key services (all in `src/services/`):
- `RealisedVolatilityCalculator(trading_days_per_year=252).rolling(returns, window)` = `returns.rolling(window).std() * sqrt(252)`; `.annualise(daily_std)`. `EwmaVolatilityCalculator(...).forecast(returns)`.
- `PortfolioReturnService.build_portfolio_series(adjusted_close)` — equal weights, monthly rebalance (`REBALANCE_PERIOD_ALIAS="M"`), `INITIAL_PORTFOLIO_VALUE=100.0`, weight-sum validated to 1e-9.
- `ElevatedVolatilityLabelService.build_labels(portfolio_returns)` — forward 20d realised vol = `rolling(20).shift(-20)`; threshold = **expanding** quantile 0.667 of the *observable* (`shift(+20)`) forward vol, `min_periods=756`; label = `forward_vol >= threshold`.
- `WalkForwardSplitter(test_years=(2015..2020), purge_trading_days=20, inner_fold_count, training_window=ExpandingTrainingWindow())`: `.split(dates)`, `.deployment_fold(dates)`. Purges 20 trading days at every train/test and inner-validation boundary; inner blocks are spread across the whole training window, not recent-only, because events cluster. `RollingTrainingWindow` is the swappable policy. `LeakageValidationService.validate_cutoff(...)` raises `DataLeakageError`.
- `OperatingPointSelector.select(validation_rows) -> OperatingPoint` with `ThresholdMetricsService` / `FoldThresholdMetricsService`: threshold grid 0.05..0.95 step 0.01, `TARGET_ELEVATED_PRECISION=0.60`, `MINIMUM_ELEVATED_RECALL=0.10`, bands `normal/uncertain/elevated`.
- `CalibrationService`: `reliability_table`, `expected_calibration_error`, `calibration_slope_and_intercept`, `brier_decomposition` (reliability/resolution/uncertainty); `CALIBRATION_BIN_COUNT=5`, `PROBABILITY_CLIP=1e-6`.
- `BlockBootstrapService.paired_difference_interval(...)` — block bootstrap CI for paired metric differences (the correct significance test for autocorrelated daily series).
- Also: `StratifiedAucService`, `WindowAucService`, `InDistributionService`, `HorizonRelabelService`, `DriverAttributionService`, `BandAssignmentService`, `HyperparameterSelectionService`, `LockboxEvaluationService`, `ConstituentStatisticsService`, `DatasetAssemblyService`, `FeatureAssemblyService`, `WalkForwardEvaluationService`.

Features (`src/features/`, 22 columns in 5 blocks, names in `constants/features.py`): `VolatilityStateFeatureBuilder` (rv_5/20/60/252, ratios 5/20 and 20/60, 252-min expanding rank), `CrossSectionalFeatureBuilder` (mean pairwise corr 60, corr change 20/60, mean constituent vol 20, diversification ratio 20, breadth above 50d trend), `TailRiskFeatureBuilder` (current drawdown, days since 252 high, downside vol 20, worst daily return 20, negative-day fraction 20), `RangeVolumeFeatureBuilder` (Parkinson vol 20 with `PARKINSON_SCALING_DENOMINATOR=4.0`, Parkinson/close ratio, dollar-volume ratio 20/60), `MarketContextFeatureBuilder` (market rv_20, relative vol to market 20). Each exposes `feature_names() -> tuple[str,...]` and `build(context: FeatureContext) -> pd.DataFrame`.

Predictors: `LogisticVolatilityPredictor(inverse_regularisation_strength)` with `standardised_coefficients()` and `feature_contributions(dataset)`; `GradientBoostedVolatilityPredictor(boosting_iterations)`; baselines `BaseRateBaseline()`, `ThresholdRelativeVolatilityBaseline(baseline_name, score_column)`; all implement `fit(dataset, labels)` / `predict_probability(dataset) -> pd.Series` / `name()`.

Period discipline (`constants/periods.py`): burn-in 2005-2007, development 2008-2020,
lockbox_stress 2021-2022, lockbox_calm 2023-2025. Lockbox access is guarded by
`LockboxAccessError` / `NotALockboxPeriodError`.

Scripts: `build_dataset.py`, `build_portfolio_returns.py`, `run_walk_forward.py`,
`report_baselines.py`, `report_operating_point.py`, `report_in_distribution.py`,
`report_window_sensitivity.py`, `report_horizon_sensitivity.py`,
`build_dashboard_artifacts.py`, `build_lockbox_artifacts.py`, `evaluate_lockbox.py`.

---

## 13. investor_report — `projects/investor_report/`

Fundamental equity research on US managed-care names (`UNH, ELV, CNC, MOH, HUM, CI, CVS`).
Analysis modules in `analysis/`: `xbrl_extractor.py` (SEC 10-Q/10-K XBRL -> rows),
`quarterly_builder.py`, `normalised_earnings.py` (`BASELINE_FIRST_YEAR=2014`,
`BASELINE_LAST_YEAR=2019`, `BLENDED_TAX_RATE=0.23`, `TRAILING_QUARTERS=4`),
`recovery_valuation.py`, `macro_alternative_test.py`, `market_metrics.py`, `build_figures.py`.
Raw inputs: FRED CSVs (`fred_DGS10`, `fred_SP500`, `fred_CPIMEDSL`, ...) and filing text dumps;
cleaned outputs in `data/clean/*.csv`. `ASSUMPTIONS.md`, `SOURCES.md`, `CHECKLIST.md` document
provenance. Reusable: the raw -> clean CSV pipeline shape, the provenance-file discipline, and
`market_metrics.py`'s log-return/drawdown metric set.

---

## 14. Grading / test-harness conventions

- `<root>/grading/grading.py`: `GradeResult = namedtuple("GradeResult", ["outcome","points","msg"])`, `class Grader`, `IncorrectOutput`, `TimeoutException`, `time_limit(seconds, msg)`, `run_with_timeout(func, timeout_seconds, pos_args, keyword_args)` (separate process), pytest fixture `grader(request)`.
- Each project has a `grade_*.py` driver writing `points.txt` and `comments.txt` into the CWD. Recorded scores: assess_learners 40.0, optimization 64.0, marketsim 87.0, strategy_learner 60.0.
- Test cases are declarative namedtuples. `grade_strategy_learner.py`: `StrategyTestCase(description, insample_args, outsample_args, benchmark_type, benchmark, impact, train_time, test_time, max_time, seed)`, four cases — `ML4T-220` (benchmark 1.0, "clean"), `AAPL` (0.1582, "stock"), `SINE_FAST_NOISE` (2.0, "noisy"), `UNH` (-0.2524, "stock"); in-sample 2008-2009, out-of-sample 2010-2011, `sv=100000`, `train_time=25 s`, `test_time=5 s`, `max_time=60 s`, `seed=1481090000`. `MAX_HOLDINGS=1000` enforced on returned trades.
- Grader benchmark: buy `max_holdings` on the first trading day, sell on the last — `compute_benchmark(sd, ed, sv, symbol, market_impact, commission_cost, max_holdings)`.
- Grader's own `compute_portvals(orders_df, start_date, end_date, startval, market_impact=0.0, commission_cost=0.0)` adds a `_CASH` column priced 1.0 and charges `commission_cost + abs(shares) * price * market_impact`; `eval_policy_2` converts a trades DataFrame to an orders DataFrame (`Shares, Order, Symbol`) first. This file is legacy and uses removed pandas APIs (`DataFrame.append`, `pd.np`, chained assignment).
- Randomness: student code must not seed; graders seed externally. p8's `testproject.py` seeds with the GT ID for reproducible report figures.

---

## 15. US-market-specific items requiring adaptation for NSE/India

| Item | Where | NSE/India change |
|---|---|---|
| SPY as the trading-day calendar (`dropna(subset=["SPY"])`) | `util.get_data` | Needs an NSE holiday calendar or an index series (NIFTY 50) as the alignment key; NSE has its own holiday list and occasional special/muhurat sessions. |
| `addSPY=True` default and SPY as the benchmark | `util.py`, `optimization.py`, `marketsim.test_code` | NIFTY 50 / NIFTY 500 benchmark symbol. |
| `TRADING_DAYS_PER_YEAR = 252` (Sharpe, annualised vol) | every metrics function | NSE is typically ~245-252 sessions/yr; pick and centralise one constant. |
| `commission = 9.95` flat US$ per order | `marketsim.compute_portvals` default | India is percentage brokerage + STT + exchange txn charge + SEBI fee + stamp duty + GST, and differs for delivery vs intraday and buy vs sell. Flat-per-order is wrong; needs a tiered/percentage cost model with per-leg asymmetry. |
| `impact = 0.005` as a flat fraction of notional, paid on both sides | `marketsim`, `marketsimcode`, StrategyLearner label floor | Keep as a model, but NSE tick size, circuit limits (price bands) and lower liquidity in mid/small caps argue for a size-aware impact function. |
| No leverage / margin / short-sale constraint | `compute_portvals` (all variants) | Indian equity cash-segment shorting is intraday-only; delivery shorts are impossible. A platform simulator must enforce this (or restrict shorts to F&O). |
| `$` axis labels, `Price ($)` | p6 `indicators.py` plot code | Rupee labels. |
| Per-symbol CSV with `Date,Open,High,Low,Close,Volume,Adj Close` descending | `<root>/data/` | Adjusted close must be constructed from corporate actions (bonus, split, dividend) for NSE; no single free feed provides a clean `Adj Close` the way the course data does. Replace with Postgres tables. |
| Price-only, adjusted-close-only feature set | all indicators | Fine as-is, but Indian specifics (circuit-limit days, series type EQ/BE, T2T scrips) should be flags on the bar table. |
| `start_val = 1000000` / `100000` USD | `compute_portvals`, drivers | Currency-neutral but re-scale for realistic INR position sizing. |
| Fixed `POSITION_SIZE = 1000` shares, holdings in `{-1000, 0, +1000}` | p6 TOS, p8 both strategies | Share counts should be derived from capital and lot/tick conventions, not hardcoded. |
| 2008-2011 in-sample/out-of-sample split | p6, p8, graders | Indian regime history differs (2008 GFC, 2013 taper, 2016 demonetisation, 2020 COVID, 2021-22); choose splits on NSE regimes. |
| yfinance `auto_adjust=True`, `^VIX`, US tickers | `investor_dashboard` | `^NSEI`, `INDIAVIX`, `.NS` suffixes; India VIX history starts 2008. |
| FRED macro series | `investor_report` | RBI / MOSPI / CMIE equivalents. |
