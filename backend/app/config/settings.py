"""Environment-backed settings. Every value is read from the process
environment or from .env with the prefix QP_; no component holds an inline
default of its own."""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.constants.jobs import DEFAULT_WORKER_JOB_TYPES
from app.constants.labeling import MINIMUM_FORWARD_DAYS
from app.constants.learners import DEFAULT_FORWARD_DAYS
from app.constants.simulation import EXECUTION_DELAY_DAYS

ENV_PREFIX = "QP_"
ENV_FILE_NAME = ".env"
SETTING_LIST_SEPARATOR = ","


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=ENV_FILE_NAME,
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    database_url: PostgresDsn = Field(
        default=PostgresDsn("postgresql+psycopg://quant:quant@localhost:5432/quant_platform")
    )
    database_pool_size: int = Field(default=5, ge=1)
    database_pool_max_overflow: int = Field(default=5, ge=0)

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    frontend_origin: str = "http://localhost:5173"

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "text"] = "json"

    model_artifact_dir: Path = Path("./runtime/models")
    export_temp_dir: Path = Path("./runtime/exports")

    worker_concurrency: int = Field(default=1, ge=1)
    worker_job_types: tuple[str, ...] = DEFAULT_WORKER_JOB_TYPES
    job_poll_interval_seconds: float = Field(default=1.0, gt=0)
    job_heartbeat_interval_seconds: float = Field(default=5.0, gt=0)
    job_heartbeat_timeout_seconds: int = Field(default=60, gt=0)
    job_timeout_seconds: int = Field(default=1800, gt=0)
    max_job_attempts: int = Field(default=3, ge=1)
    progress_throttle_seconds: float = Field(default=0.5, ge=0)

    # Whether a read may fetch the span it was asked for. On, a plot or a run
    # that names a span nobody has opened before fetches and keeps it instead
    # of refusing. Off, only the explicit sync jobs reach the vendor, which is
    # what the test suites and an offline session want.
    auto_fetch_missing_bars: bool = True

    yfinance_request_timeout_seconds: int = Field(default=30, gt=0)
    yfinance_max_retries: int = Field(default=3, ge=0)
    yfinance_retry_backoff_seconds: float = Field(default=2.0, gt=0)

    default_exchange_key: str = "NSE"
    default_vendor_key: str = "yfinance"
    default_timeframe: str = "1d"
    nse_calendar_symbol: str = "^NSEI"
    nse_benchmark_symbol: str = "^NSEI"
    nse_trading_days_per_year: int = Field(default=252, ge=200, le=366)

    # Shipped at the label horizon rather than below it: a forward-return
    # label spans forward_days bars and is entered execution_delay_days
    # later, so anything smaller leaves the last label of a period reading
    # prices the next period owns. A purge of zero is refused, never a
    # window with the gaps taken out.
    #
    # The floor is only the shortest horizon any version could ask for - the
    # smallest legal forward return plus the execution delay - because the
    # purge is one global setting while the horizon is per-version. It is a
    # backstop against an obviously illegal configuration; the check that
    # matters is WindowValidator's, against the horizon of the version under
    # validation, and it stays there.
    purge_trading_days: int = Field(
        default=DEFAULT_FORWARD_DAYS + EXECUTION_DELAY_DAYS,
        ge=MINIMUM_FORWARD_DAYS + EXECUTION_DELAY_DAYS,
    )
    warmup_safety_multiplier: float = Field(default=1.5, ge=1.0)

    default_starting_capital: Decimal = Decimal("1000000.00")
    # The share of live portfolio equity a target position is sized to, applied
    # at the moment the order is placed and priced off the current bar. Equity
    # is re-read for every order, not every bar: an order is placed only when
    # the executed target position changes, and a position already held keeps
    # its share count until the signal does, so the strategy compounds through
    # the size of each new order and never trims what it already holds. The
    # fraction can sit near fully invested because no order outruns the cash on
    # hand: the target position is sized from current equity and clamped to
    # what is affordable, and a short that flips to long is recomputed from the
    # equity that survived the short rather than doubling a frozen share count.
    default_capital_fraction: Decimal = Decimal("0.95")
    default_cost_model_key: str = "india_equity"

    @field_validator("worker_job_types", mode="before")
    @classmethod
    def split_comma_separated_job_types(cls, raw: object) -> object:
        """Accept QP_WORKER_JOB_TYPES=a,b as well as a JSON array."""
        if isinstance(raw, str):
            return tuple(part.strip() for part in raw.split(SETTING_LIST_SEPARATOR) if part.strip())
        return raw

    @field_validator("default_starting_capital", "default_capital_fraction")
    @classmethod
    def reject_non_positive_money(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("must be greater than zero")
        return value

    @property
    def sqlalchemy_url(self) -> str:
        return str(self.database_url)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """The single Settings instance. Tests override it with
    app.dependency_overrides or by clearing this cache."""
    return Settings()
