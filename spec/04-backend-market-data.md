# 04 — Backend: Exchanges, Market Data and Persistence Access

> Part of the Quant Research & Backtesting Platform Phase 1 specification. Index: [README.md](README.md). Section IDs (`S-n`, `R-n`, `A-n`, `D-n`, `AC-*`) are global across every document in this folder and are never renumbered or reused.

## S-6 Components

### S-6.0 Exchange adapter and registry

- Serves: R-18, R-1, R-3, R-10, R-11.
- Purpose: the single place that knows anything venue-specific. Phase 1 registers NSE only; every other component reads venue facts through this abstraction and contains no mention of NSE.
- Public interface:
  - `app.domain.exchanges.exchange_adapter.ExchangeAdapter` (ABC), with read-only properties and methods:
    - `key: str` — e.g. `"NSE"`
    - `label: str`, `currency_code: str` (`"INR"`), `timezone_name: str` (`"Asia/Kolkata"`)
    - `trading_days_per_year: int`
    - `calendar_source_symbol: str` — the instrument whose bar dates define the session calendar (A-3)
    - `benchmark_symbol: str`
    - `supported_timeframes: tuple[Timeframe, ...]`
    - `default_cost_model_key: str`
    - `allows_delivery_short: bool`
    - `normalize_symbol(self, raw_symbol: str) -> str`
    - `to_vendor_symbol(self, symbol: str, vendor_key: str) -> str`
    - `validate_symbol(self, symbol: str) -> None` — raises `InvalidSymbolFormatError`
  - `app.domain.exchanges.nse_exchange_adapter.NseExchangeAdapter(settings: ExchangeSettings)` — `key="NSE"`, `currency_code="INR"`, `timezone_name="Asia/Kolkata"`, `trading_days_per_year=252`, `calendar_source_symbol="^NSEI"`, `benchmark_symbol="^NSEI"`, `supported_timeframes=(Timeframe.DAILY,)`, `default_cost_model_key="india_equity"`, `allows_delivery_short=False` (A-6). `normalize_symbol` upper-cases and strips whitespace; `to_vendor_symbol` appends `.NS` for `vendor_key == "yfinance"` and raises `UnsupportedVendorError` otherwise; `validate_symbol` enforces `^[A-Z0-9&-]{1,20}$`.
  - `app.domain.exchanges.exchange_registry.ExchangeRegistry` — `register(adapter)`, `get(key) -> ExchangeAdapter` (raises `UnknownExchangeError`), `all() -> tuple[ExchangeAdapter, ...]`. Module singleton `EXCHANGE_REGISTRY`, populated by `app.domain.exchanges.builtin_exchanges.register_builtin_exchanges(registry, settings)`.
  - `app.domain.market.timeframe.Timeframe` (`enum.StrEnum`): `DAILY = "1d"` only in Phase 1; `bars_per_year(self, exchange: ExchangeAdapter) -> int`.
- Behavior: nothing in `services/`, `repositories/`, `routers/` or the rest of `domain/` reads a venue constant directly. `TRADING_DAYS_PER_YEAR`, `CALENDAR_SYMBOL` and `BENCHMARK_SYMBOL` of S-11.1 are inputs to `NseExchangeAdapter`'s construction, not globals read at a use site; `MetricsService`, `BenchmarkService` and `TradingCalendarService` all receive the resolved adapter. A `GET /api/catalog/exchanges` endpoint (S-8.3) serves the registry so the UI never hardcodes a venue either.
- Dependencies: none — this is the innermost layer.
- Errors: `UnknownExchangeError` (`ERR_UNKNOWN_EXCHANGE`), `InvalidSymbolFormatError` (`ERR_INVALID_SYMBOL_FORMAT`), `UnsupportedVendorError` (`ERR_UNSUPPORTED_VENDOR`), `UnsupportedTimeframeError` (`ERR_UNSUPPORTED_TIMEFRAME`).
- Test profile: Python microservice — unit level, plus the registry-contract test of AC-ext-1 that asserts every registered adapter satisfies the full property set.

### S-6.1 Settings and application bootstrap

- Serves: R-1.
- Purpose: one environment-backed settings object, one FastAPI app factory, one worker entry point.
- Public interface:
  - `app.config.settings.Settings` (pydantic-settings `BaseSettings`, `env_prefix="QP_"`, `env_file=".env"`) with every field of S-11.
  - `app.config.settings.get_settings() -> Settings` — `functools.lru_cache`d.
  - `app.main.create_app(settings: Settings | None = None) -> fastapi.FastAPI` — registers routers, the exception handler of S-10.1, CORS for `FRONTEND_ORIGIN`, and `GET /health`.
  - `app.worker.run_worker(settings: Settings | None = None) -> None`.
- Behavior: `create_app` builds a SQLAlchemy engine from `DATABASE_URL`, stores a `sessionmaker` on `app.state.session_factory`, and wires dependency providers in `app.dependencies.build_dependencies(settings)`. No schema is created at startup; `GET /health` returns `503` with `ERR_MIGRATION_PENDING` when the Alembic head in `migrations/versions` differs from `alembic_version.version_num`.
- Dependencies: none beyond the standard library, pydantic-settings and SQLAlchemy.
- Errors: `ERR_MIGRATION_PENDING` (503), `ERR_DATABASE_UNAVAILABLE` (503).
- Test profile: Python microservice — API contract level for `GET /health`, unit level for `Settings` defaults.

### S-6.2 Price source abstraction and Yahoo Finance adapter

- Serves: R-2 (A-2).
- Purpose: the only outbound network boundary; fetch raw adjusted daily bars for a ticker.
- Public interface:
  - `app.repositories.price_source_repository.PriceSourceRepository` (ABC): `vendor_key: str`; `supported_timeframes: tuple[Timeframe, ...]`; `fetch_bars(self, vendor_symbol: str, timeframe: Timeframe, start_date: datetime.date, end_date: datetime.date) -> pandas.DataFrame`. The frame is indexed by a timezone-naive `DatetimeIndex` named `date`, with float columns `open`, `high`, `low`, `close`, `volume`, sorted ascending, no duplicate index entries.
  - `app.repositories.yfinance_price_source_repository.YFinancePriceSourceRepository(request_timeout_seconds: int, max_retries: int, retry_backoff_seconds: float)` — `vendor_key = "yfinance"`, `supported_timeframes = (Timeframe.DAILY,)`; raises `UnsupportedTimeframeError` for any other timeframe.
  - `app.repositories.price_source_registry.PriceSourceRegistry` — `register(repository)`, `get(vendor_key) -> PriceSourceRepository` (raises `UnknownVendorError`), `all()`. A second vendor (a broker feed, a CSV importer) is one new file plus one registration line (S-24.2).
- Behavior:
  0. Raise `UnsupportedTimeframeError` when `timeframe not in supported_timeframes`.
  1. Call `yfinance.download(vendor_symbol, start=start_date, end=end_date + 1 day, interval="1d", auto_adjust=True, progress=False, threads=False, timeout=request_timeout_seconds)`.
  2. Flatten a `MultiIndex` column frame to single level; lowercase and rename columns; drop rows where `close` is null.
  3. Raise `PriceDownloadError` after `max_retries` attempts with exponential backoff `retry_backoff_seconds * 2 ** attempt`.
  4. Raise `EmptyPriceResponseError` when the response has zero rows and the requested range contains at least one trading day already present in `trading_days`.
  5. Raise `PriceDownloadError` when any of `open`, `high`, `low`, `close` is `<= 0`, when `high < low`, or when `volume < 0`, naming the offending date.
- Dependencies: `yfinance` only. No other component imports `yfinance`.
- Errors: `PriceDownloadError` (`ERR_PRICE_DOWNLOAD_FAILED`), `EmptyPriceResponseError` (`ERR_PRICE_RESPONSE_EMPTY`), `UnsupportedTimeframeError` (`ERR_UNSUPPORTED_TIMEFRAME`), `UnknownVendorError` (`ERR_UNKNOWN_VENDOR`).
- Test profile: Python microservice — unit level with the yfinance call stubbed at this class boundary (the only permitted network stub, reason: no vendor sandbox exists).

### S-6.3 Trading calendar and market data sync

- Serves: R-2, R-3 (A-3).
- Purpose: own the NSE trading-day calendar and the idempotent bar upsert.
- Public interface:
  - `app.services.trading_calendar_service.TradingCalendarService(bar_repository: BarRepository, price_source: PriceSourceRepository, exchange: ExchangeAdapter)` — the calendar instrument comes from `exchange.calendar_source_symbol`, never from a module constant
    - `sync_calendar(self, start_date: date, end_date: date) -> int` — returns rows inserted.
    - `get_trading_days(self, start_date: date, end_date: date) -> list[date]`
    - `shift_trading_days(self, anchor: date, offset: int) -> date` — raises `CalendarRangeError` when the shift leaves the stored calendar.
    - `assert_covers(self, start_date: date, end_date: date) -> None` — raises `CalendarCoverageError`.
  - `app.services.market_data_sync_service.MarketDataSyncService(bar_repository, price_source_registry: PriceSourceRegistry, calendar_service, exchange: ExchangeAdapter, max_listing_lag_rows: int)`
    - `sync_symbol(self, symbol_id: int, start_date: date, end_date: date, progress: ProgressReporter) -> SymbolSyncResult`
    - `sync_universe(self, symbol_ids: list[int], start_date: date, end_date: date, progress: ProgressReporter) -> list[SymbolSyncResult]`
  - `app.models.api.symbol_sync_result.SymbolSyncResult(symbol: str, bars_inserted: int, bars_updated: int, first_date: date | None, last_date: date | None, missing_trading_days: int)`
- Behavior of `sync_calendar`: fetch `exchange.calendar_source_symbol` bars, take the index dates, `INSERT ... ON CONFLICT (exchange_id, trade_date) DO NOTHING` into `trading_days`.
- Behavior of `sync_symbol`:
  1. `calendar_service.assert_covers(start_date, end_date)`.
  2. Resolve the vendor through `price_source_registry.get(symbols.vendor_key)` and fetch bars for `symbols.vendor_symbol` at `Timeframe.DAILY`.
  3. Reindex onto `get_trading_days(start_date, end_date)`, then `.ffill().bfill()` in that order — the ML4T fill convention; count pre-fill nulls as `missing_trading_days`.
  4. Reject the symbol with `InsufficientPriceHistoryError` when the count of leading all-null rows exceeds `max_listing_lag_rows` and the symbol's `listed_on` is null.
  5. Upsert with `INSERT ... ON CONFLICT (symbol_id, trade_date) DO UPDATE SET open=..., high=..., low=..., close=..., volume=..., updated_at=now()`, and `DO UPDATE` only when a value actually differs, so re-running an unchanged range reports `bars_updated = 0`.
  6. Report progress as `(index + 1) / len(symbol_ids)` through `progress`.
- Dependencies: `BarRepository`, `PriceSourceRepository`, `TradingCalendarService` — all abstractions.
- Errors: `CalendarCoverageError` (`ERR_CALENDAR_NOT_COVERED`), `CalendarRangeError` (`ERR_CALENDAR_RANGE`), `InsufficientPriceHistoryError` (`ERR_INSUFFICIENT_HISTORY`), plus propagated S-6.2 errors.
- Test profile: Python microservice — integration level against a real Postgres (testcontainers); the price source is the only fake.

### S-6.4 Bar repository

- Serves: R-2, R-3.
- Purpose: all bar and calendar persistence; the single data chokepoint, replacing ML4T's `util.get_data`.
- Public interface (`app.repositories.bar_repository.BarRepository` ABC, implemented by `PostgresDailyBarRepository(session_factory)`):
  - `timeframe: Timeframe`
  - `upsert_bars(self, symbol_id: int, bars: pandas.DataFrame) -> BarUpsertResult`
  - `get_close_series(self, symbol: str, start_date: date, end_date: date) -> pandas.Series` — name is the symbol, index is a `DatetimeIndex` of trading days, dtype `float64`, forward-then-backward filled, raising `MissingBarDataError` when the symbol has no row inside the range.
  - `get_bar_frame(self, symbol: str, start_date: date, end_date: date, columns: tuple[str, ...]) -> pandas.DataFrame`
  - `insert_trading_days(self, trade_dates: list[date]) -> int`
  - `get_trading_days(self, start_date: date, end_date: date) -> list[date]`
  - `get_symbol_coverage(self, symbol_id: int) -> BarCoverage` (`first_date`, `last_date`, `bar_count`)
- Behavior: every query selects explicit columns; no `SELECT *`. `get_close_series` reads `(trade_date, close)` ordered by `trade_date` and reindexes onto the calendar before filling.
  - `app.repositories.bar_repository_registry.BarRepositoryRegistry` — `register(repository)`, `get(timeframe: Timeframe) -> BarRepository` (raises `UnsupportedTimeframeError`). Phase 1 registers `PostgresDailyBarRepository` for `Timeframe.DAILY` only; intraday support is one new repository plus one registration line and one migration, with no change to any caller (S-24.3).
- Errors: `MissingBarDataError` (`ERR_NO_BAR_DATA`), `UnknownSymbolError` (`ERR_UNKNOWN_SYMBOL`), `UnsupportedTimeframeError` (`ERR_UNSUPPORTED_TIMEFRAME`).
- Test profile: Postgres — migration, constraint and query levels against a real database; never mocked.

