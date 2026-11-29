# 02 — Infrastructure, Configuration and Constants

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

## S-11 Configuration and constants

Serves: R-1, R-3, R-4, R-10, R-11, R-12, R-13, R-15.

### S-11.0 Local infrastructure

Serves: R-1.

Four processes, one of which is a container. Nothing else is installed.

| File | Contents |
|---|---|
| `docker-compose.yml` | one service, `postgres:16-alpine`, port `5432`, a named volume `quant_pgdata`, environment from `.env`, and `infra/postgres/init.sql` mounted into `/docker-entrypoint-initdb.d/`. No Redis, no broker, no API container: the backend and frontend run from source so a developer can set a breakpoint (D-2). |
| `infra/postgres/init.sql` | `CREATE ROLE`, `CREATE DATABASE`, `CREATE EXTENSION IF NOT EXISTS pgcrypto`. It creates no table: every table comes from Alembic (S-7.11). |
| `.env.example` | every `QP_`-prefixed setting of S-11.1 with its default and a one-line comment. `.env` is git-ignored. |
| `backend/pyproject.toml` | Python 3.12, `uv` as the resolver. Runtime: `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `sqlalchemy>=2`, `psycopg[binary]`, `alembic`, `pandas`, `numpy`, `yfinance`, `structlog`. Dev: `pytest`, `pytest-asyncio`, `httpx`, `testcontainers[postgres]`, `ruff`, `mypy`, `import-linter`, `mutmut`. |
| `frontend/package.json` | React 19, TypeScript strict, Vite, `@tanstack/react-query`, `recharts`, `react-router`. Dev: `vitest`, `@testing-library/react`, `msw`, `@playwright/test`, `eslint`, `prettier`. |
| `Makefile` | `db`, `migrate`, `api`, `worker`, `web`, `test`, `check`, `fmt`, `seed`. `make check` is the gate of S-15.4. |
| `README.md` | purpose, the repository structure of S-4, the five install commands of S-19.1, how to run each suite, and the two warnings of S-14: the platform has no authentication, and `API_HOST` must stay on loopback. |

`make seed` is a convenience script (`backend/scripts/seed_demo.py`) that syncs the calendar and one symbol over a short range so a fresh clone has something to backtest; it calls the same services as the API, never raw SQL.


### S-11.1 Environment-backed settings (`app/config/settings.py`, prefix `QP_`)

| Name | Type | Default | Effect |
|---|---|---|---|
| `DATABASE_URL` | `PostgresDsn` | `postgresql+psycopg://quant:quant@localhost:5432/quant_platform` | connection target |
| `DATABASE_POOL_SIZE` | `int` | `5` | engine pool |
| `DATABASE_POOL_MAX_OVERFLOW` | `int` | `5` | engine pool |
| `API_HOST` | `str` | `127.0.0.1` | bind address; loopback by default (S-14) |
| `API_PORT` | `int` | `8000` | |
| `FRONTEND_ORIGIN` | `str` | `http://localhost:5173` | the single allowed CORS origin |
| `LOG_LEVEL` | `str` | `INFO` | root log level |
| `LOG_FORMAT` | `Literal["json","text"]` | `json` | structured logs by default |
| `MODEL_ARTIFACT_DIR` | `Path` | `./var/models` | D-9 artifact root |
| `EXPORT_TEMP_DIR` | `Path` | `./var/exports` | CSV streaming scratch |
| `WORKER_CONCURRENCY` | `int` | `1` | worker processes started by `make worker` |
| `WORKER_JOB_TYPES` | `tuple[str, ...]` | all three | lets a user dedicate a worker to sync |
| `JOB_POLL_INTERVAL_SECONDS` | `float` | `1.0` | claim polling |
| `JOB_HEARTBEAT_INTERVAL_SECONDS` | `float` | `5.0` | heartbeat write |
| `JOB_HEARTBEAT_TIMEOUT_SECONDS` | `int` | `60` | stale-job release |
| `JOB_TIMEOUT_SECONDS` | `int` | `1800` | hard per-job limit (A-5) |
| `MAX_JOB_ATTEMPTS` | `int` | `3` | before `ERR_JOB_ABANDONED` |
| `PROGRESS_THROTTLE_SECONDS` | `float` | `0.5` | minimum gap between progress writes |
| `YFINANCE_REQUEST_TIMEOUT_SECONDS` | `int` | `30` | vendor timeout |
| `YFINANCE_MAX_RETRIES` | `int` | `3` | vendor retries |
| `YFINANCE_RETRY_BACKOFF_SECONDS` | `float` | `2.0` | backoff base |
| `DEFAULT_EXCHANGE_KEY` | `str` | `NSE` | the exchange a request assumes when it names none |
| `DEFAULT_VENDOR_KEY` | `str` | `yfinance` | the price source a new symbol assumes |
| `DEFAULT_TIMEFRAME` | `str` | `1d` | the only Phase 1 value (D-12) |
| `NSE_CALENDAR_SYMBOL` | `str` | `^NSEI` | construction input to `NseExchangeAdapter` (A-3); no component reads it directly |
| `NSE_BENCHMARK_SYMBOL` | `str` | `^NSEI` | construction input to `NseExchangeAdapter` (R-11) |
| `NSE_TRADING_DAYS_PER_YEAR` | `int` | `252` | construction input to `NseExchangeAdapter`; annualization reads `exchange.trading_days_per_year` |
| `PURGE_TRADING_DAYS` | `int` | `10` | R-13 train/evaluation gap |
| `WARMUP_SAFETY_MULTIPLIER` | `float` | `1.5` | S-6.5 warmup padding |
| `DEFAULT_STARTING_CAPITAL` | `Decimal` | `1000000.00` | INR |
| `DEFAULT_CAPITAL_FRACTION` | `Decimal` | `0.95` | S-6.11 sizing |
| `DEFAULT_COST_MODEL_KEY` | `str` | `india_equity` | |

### S-11.2 `app/constants/market.py`

`MAX_LISTING_LAG_ROWS = 10`; `PRICE_COLUMNS = ("open", "high", "low", "close", "volume")`; `CLOSE_COLUMN = "close"`; `DATE_INDEX_NAME = "date"`; `EARLIEST_SUPPORTED_DATE = date(2005, 1, 1)`. Venue-specific literals live in `app/constants/exchanges/nse.py` — `NSE_KEY = "NSE"`, `NSE_LABEL`, `NSE_CURRENCY_CODE = "INR"`, `NSE_TIMEZONE_NAME = "Asia/Kolkata"`, `NSE_VENDOR_SYMBOL_SUFFIX = ".NS"`, `NSE_SYMBOL_PATTERN` — read only by `NseExchangeAdapter`. A second venue adds `app/constants/exchanges/<venue>.py` and touches nothing else, which is the test of R-18 at the constants layer.

### S-11.3 `app/constants/indicators.py`

`MINIMUM_WARMUP_BARS = 30`; `MAX_INDICATOR_WINDOW = 250`; `SPAN_WARMUP_MULTIPLIER = 2`; per-indicator defaults and bounds as the `ParameterSpec` tuples of S-6.5; threshold constants kept for rule-builder presets: `RSI_OVERBOUGHT = 70`, `RSI_OVERSOLD = 30`, `BOLLINGER_UPPER_BAND = 1.0`, `BOLLINGER_LOWER_BAND = -1.0`, `BOLLINGER_MEAN = 0.0`, `MOMENTUM_THRESHOLD = 0.05`, `PPO_TREND_CUTOFF = 0.0`.

### S-11.4 `app/constants/simulation.py`

`DEFAULT_COST_MODEL_KEY` now lives on the exchange adapter, not here. `EXECUTION_DELAY_DAYS = 1`; `ALLOW_SHORT_DEFAULT = False`; `ALLOW_NEGATIVE_CASH_DEFAULT = False`; `POSITION_STATES = (-1, 0, 1)`; `ACTION_TO_POSITION = (-1, 0, 1)`; `COST_DECIMAL_PLACES = 4`; `EQUITY_INSERT_BATCH_SIZE = 2000`; `MINIMUM_METRIC_BARS = 2`; `RISK_FREE_RATE = 0.0`; `DEFAULT_IMPACT_MODEL_KEY = "proportional"`; `DEFAULT_POSITION_SIZER_KEY = "fixed_capital_fraction"`; `DEFAULT_BENCHMARK_POLICY_KEY = "buy_and_hold"`; `PROMOTED_METRIC_KEYS = ("cumulative_return","average_daily_return","std_daily_return","sharpe_ratio","maximum_drawdown","final_value")` — the metrics that have their own sortable column in `backtest_runs` (S-7.7); `BENCHMARK_CAPITAL_FRACTION = Decimal("1.0")`; `MAX_COMPARISON_RUNS = 6`.

`DEFAULT_INDIA_COST_RATES = IndiaCostRates(brokerage_fraction=Decimal("0.0003"), brokerage_cap_per_order=Decimal("20"), securities_transaction_tax_fraction=Decimal("0.001"), exchange_transaction_charge_fraction=Decimal("0.0000297"), sebi_turnover_fee_fraction=Decimal("0.000001"), stamp_duty_fraction_buy=Decimal("0.00015"), goods_and_services_tax_fraction=Decimal("0.18"), depository_charge_per_sell_order=Decimal("13.50"))` and `DEFAULT_IMPACT_FRACTION = Decimal("0.0005")`. Every value carries a docstring line naming what it models; the whole table is overridable per run through `cost_model_overrides` (S-8.6), so a stale statutory rate is a configuration change, not a code change.

`FLAT_COMMISSION_ML4T = Decimal("9.95")` and `FLAT_IMPACT_ML4T = Decimal("0.005")` exist solely for the ML4T parity test (AC-sim-5).

### S-11.5 `app/constants/learners.py`

`learners.py`: `LEARNER_KEYS = ("linear_regression", "decision_tree", "random_forest", "q_learning")`; `LEAF_MARKER = -1`; `TIE_BREAK_LABEL = 0`; `DEFAULT_LEAF_SIZE = 5`; `DEFAULT_BAGS = 50`; `MINIMUM_TRAINING_ROWS = 60`; `DEFAULT_FORWARD_DAYS = 10`; `DEFAULT_BUY_QUANTILE = 0.67`; `DEFAULT_SELL_QUANTILE = 0.33`; `ROUND_TRIP_TRADE_COUNT = 2`; `DEFAULT_MINIMUM_HOLDING_DAYS = 5`; `DEFAULT_DISCRETIZER_BIN_COUNT = 10`; `Q_LEARNING_TRAINING_EPOCHS = 50`.

There is no `tuning.py` in Phase 1: parameter optimization is deferred (D-6, S-6.8d), so its constants — a sample budget, a validation fraction, a minimum fit quality — would configure code that does not exist.

### S-11.8 `app/constants/search.py`

Serves R-19, R-20. Every candidate list lives here, so widening a search is a constant change rather than a code change, and A-5's cost bound is readable in one place.

Periods: `MINIMUM_PERIOD_TRADING_DAYS = 60` — the floor that stops a one-bar validation period from producing a zero standard error and a band that contains every trial (S-6.21.5). `PURGE_TRADING_DAYS` stays in `simulation.py`, because it is one value applied at both boundaries.

Band: `STANDARD_ERROR_MULTIPLE = 3.0`, carried over from the user's `assess_learners/testlearner.py`; snapshotted onto each search run so changing it never moves an old band (S-7.12).

Objective: `DEFAULT_SEARCH_OBJECTIVE = "sharpe_ratio"` — a `MetricRegistry` key, not a member of a closed tuple (D-17).

Decision tree (S-6.23.1): `DECISION_TREE_LEAF_SIZE_CANDIDATES = (1, 5, 10, 20, 30, 50)`, the `MAX_LEAF_SIZE = 50` ceiling of `assess_learners`; `DECISION_TREE_REPEAT_COUNT = 1`, because the median-split tree is deterministic given its data, so repeats would measure nothing.

Random forest (S-6.23.2): `RANDOM_FOREST_LEAF_SIZE_CANDIDATES = (5, 8, 12, 20, 30)` and `RANDOM_FOREST_BAG_COUNT_CANDIDATES = (20, 30, 50)`, both exactly as in the user's `grid_search_leaf_size_and_bags.py`; `RANDOM_FOREST_REPEAT_COUNT = 5`, its `RUNS_PER_COMBINATION`. That is 15 combinations x 5 fits = 75 fits plus 75 validation backtests, the number A-5 and RK-13 are stated against.

Q-learning (S-6.23.3, A-8): `Q_LEARNING_ALPHA_CANDIDATES = (0.1, 0.2, 0.5)`; `Q_LEARNING_GAMMA_CANDIDATES = (0.9, 0.95)`; `Q_LEARNING_RAR_DECAY_CANDIDATES = (0.99, 0.999)`; `Q_LEARNING_DYNA_CANDIDATES = (0, 50)`; `Q_LEARNING_REPEAT_COUNT = 3`; `Q_LEARNING_EPOCH_BUDGET = 50`; `Q_LEARNING_PATIENCE_EPOCHS = 5`; `Q_LEARNING_CONVERGENCE_TOLERANCE = 1e-4`; `Q_LEARNING_MAX_TRIALS = 24`, which equals the full product so the cap binds only if a list is widened.

### S-11.6 `app/constants/jobs.py`

`JOB_STATUSES = ("queued", "running", "succeeded", "failed", "cancelled")` — unchanged by the search flow, because the confirmation gate is two jobs rather than a suspended status (D-15); `TERMINAL_JOB_STATUSES = ("succeeded", "failed", "cancelled")`. The legal job-type set is `JobHandlerRegistry`'s key space, not a constant tuple (S-24.17).

### S-11.7 Frontend constants

The frontend holds no entity keys, defaults or bounds: those arrive from `GET /api/catalog/*` (S-8.3). `frontend/src/constants/endpoints.ts` holds every path of S-8; `routes.ts` the router paths; `copy.ts` every user-facing string; `config.ts` holds `API_BASE_URL` (from `import.meta.env.VITE_API_BASE_URL`, default `http://localhost:8000`), `JOB_POLL_INTERVAL_MS = 1500`, `DEFAULT_PAGE_SIZE = 50`, `MAX_COMPARISON_RUNS = 6`, `CHART_HEIGHT_PX = 320`.

---

