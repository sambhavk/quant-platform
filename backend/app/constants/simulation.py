"""Execution, sizing, cost and metric constants.

The default cost-model key lives on the exchange adapter, not here: which
venue a cost model belongs to is a property of the venue.

The India statutory rates are scalars here and are assembled into the
IndiaCostRates record in app/models/api/india_cost_rates.py, because
app/constants must not import a model or a domain type (the import-linter
contract in pyproject.toml). Every rate carries the line naming what it models; the whole
table is overridable per run through cost_model_overrides, so a stale
statutory rate is a configuration change, not a code change.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Final

EXECUTION_DELAY_DAYS: Final = 1
ALLOW_SHORT_DEFAULT: Final = False
ALLOW_NEGATIVE_CASH_DEFAULT: Final = False
POSITION_STATES: Final[tuple[int, ...]] = (-1, 0, 1)
ACTION_TO_POSITION: Final[tuple[int, ...]] = (-1, 0, 1)
COST_DECIMAL_PLACES: Final = 4
EQUITY_INSERT_BATCH_SIZE: Final = 2000
MINIMUM_METRIC_BARS: Final = 2
RISK_FREE_RATE: Final = 0.0

PURGE_TRADING_DAYS_SETTING_NAME: Final = "purge_trading_days"

DEFAULT_IMPACT_MODEL_KEY: Final = "proportional"
DEFAULT_POSITION_SIZER_KEY: Final = "fixed_capital_fraction"
DEFAULT_BENCHMARK_POLICY_KEY: Final = "buy_and_hold"
COST_MODEL_KEY_INDIA_EQUITY: Final = "india_equity"
COST_MODEL_KEY_FLAT_COMMISSION: Final = "flat_commission"

TRADE_SIDE_BUY: Final = "buy"
TRADE_SIDE_SELL: Final = "sell"
TRADE_SIDES: Final[tuple[str, ...]] = (TRADE_SIDE_BUY, TRADE_SIDE_SELL)

METRIC_KEY_CUMULATIVE_RETURN: Final = "cumulative_return"
METRIC_KEY_AVERAGE_DAILY_RETURN: Final = "average_daily_return"
METRIC_KEY_STD_DAILY_RETURN: Final = "std_daily_return"
METRIC_KEY_SHARPE_RATIO: Final = "sharpe_ratio"
METRIC_KEY_MAXIMUM_DRAWDOWN: Final = "maximum_drawdown"
METRIC_KEY_FINAL_VALUE: Final = "final_value"
PROMOTED_METRIC_KEYS: Final[tuple[str, ...]] = (
    METRIC_KEY_CUMULATIVE_RETURN,
    METRIC_KEY_AVERAGE_DAILY_RETURN,
    METRIC_KEY_STD_DAILY_RETURN,
    METRIC_KEY_SHARPE_RATIO,
    METRIC_KEY_MAXIMUM_DRAWDOWN,
    METRIC_KEY_FINAL_VALUE,
)

# A benchmark that invests the whole starting capital has no cash left to pay
# its own buy-side charges, so a costed benchmark would fail with
# InsufficientCashError. One percent is the room the charges need; the
# benchmark is still, in effect, fully invested.
BENCHMARK_CAPITAL_FRACTION: Final = Decimal("0.99")
MAX_COMPARISON_RUNS: Final = 6

# Statutory and broker rates modelled by IndiaEquityCostModel.
INDIA_BROKERAGE_FRACTION: Final = Decimal("0.0003")  # discount-broker delivery brokerage
INDIA_BROKERAGE_CAP_PER_ORDER: Final = Decimal("20")  # per-order brokerage ceiling, INR
INDIA_SECURITIES_TRANSACTION_TAX_FRACTION: Final = Decimal("0.001")  # STT, both sides, delivery
INDIA_EXCHANGE_TRANSACTION_CHARGE_FRACTION: Final = Decimal("0.0000297")  # NSE turnover charge
INDIA_SEBI_TURNOVER_FEE_FRACTION: Final = Decimal("0.000001")  # SEBI turnover fee
INDIA_STAMP_DUTY_FRACTION_BUY: Final = Decimal("0.00015")  # stamp duty, buy side only
INDIA_GOODS_AND_SERVICES_TAX_FRACTION: Final = Decimal("0.18")  # GST on brokerage and charges
INDIA_DEPOSITORY_CHARGE_PER_SELL_ORDER: Final = Decimal("13.50")  # DP charge per sell order, INR

DEFAULT_IMPACT_FRACTION: Final = Decimal("0.0005")

# Defaults for the flat-commission cost model: a fixed per-order commission
# and a proportional impact fraction of notional.
FLAT_COMMISSION_DEFAULT: Final = Decimal("9.95")
FLAT_IMPACT_DEFAULT: Final = Decimal("0.005")


# --- registry member keys -------------------------------------------------
IMPACT_MODEL_KEY_PROPORTIONAL: Final = DEFAULT_IMPACT_MODEL_KEY
POSITION_SIZER_KEY_FIXED_CAPITAL_FRACTION: Final = DEFAULT_POSITION_SIZER_KEY
POSITION_SIZER_KEY_FIXED_SHARES: Final = "fixed_shares"
BENCHMARK_POLICY_KEY_BUY_AND_HOLD: Final = DEFAULT_BENCHMARK_POLICY_KEY

COST_MODEL_LABEL_INDIA_EQUITY: Final = "India cash equity (delivery)"
COST_MODEL_LABEL_FLAT_COMMISSION: Final = "Flat commission + proportional impact"
IMPACT_MODEL_LABEL_PROPORTIONAL: Final = "Proportional to notional"
POSITION_SIZER_LABEL_FIXED_CAPITAL_FRACTION: Final = "Fixed fraction of capital"
POSITION_SIZER_LABEL_FIXED_SHARES: Final = "Fixed share count"

# --- configurable parameters of the simulation members --------------------
PARAMETER_IMPACT_FRACTION: Final = "impact_fraction"
PARAMETER_IMPACT_FRACTION_LABEL: Final = "Impact fraction of notional"
PARAMETER_CAPITAL_FRACTION: Final = "capital_fraction"
PARAMETER_CAPITAL_FRACTION_LABEL: Final = "Fraction of capital per position"
PARAMETER_ROUND_LOT: Final = "round_lot"
PARAMETER_ROUND_LOT_LABEL: Final = "Round lot size"
PARAMETER_SHARES: Final = "shares"
PARAMETER_SHARES_LABEL: Final = "Shares per position"

MINIMUM_IMPACT_FRACTION: Final = 0.0
MAXIMUM_IMPACT_FRACTION: Final = 0.1
MINIMUM_CAPITAL_FRACTION: Final = 0.01
MAXIMUM_CAPITAL_FRACTION: Final = 1.0
MINIMUM_ROUND_LOT: Final = 1
MAXIMUM_ROUND_LOT: Final = 10_000
MINIMUM_SIZER_SHARES: Final = 1
MAXIMUM_SIZER_SHARES: Final = 10_000_000

DEFAULT_CAPITAL_FRACTION: Final = Decimal("1.0")
DEFAULT_ROUND_LOT: Final = 1
# The fixed-share default, so a caller that wants a round position size need
# not restate the number.
DEFAULT_FIXED_SHARES: Final = 1000

# --- SimulationResult frame and series shapes ----------------------------
PORTFOLIO_VALUE_SERIES_NAME: Final = "portfolio_value"
CASH_SERIES_NAME: Final = "cash"
TRADE_LOG_COLUMN_TRADE_DATE: Final = "trade_date"
TRADE_LOG_COLUMN_SYMBOL: Final = "symbol"
TRADE_LOG_COLUMN_SIDE: Final = "side"
TRADE_LOG_COLUMN_SHARES: Final = "shares"
TRADE_LOG_COLUMN_PRICE: Final = "price"
TRADE_LOG_COLUMN_COST_TOTAL: Final = "cost_total"
TRADE_LOG_COLUMN_CASH_AFTER: Final = "cash_after"
TRADE_LOG_COLUMN_POSITION_AFTER: Final = "position_after"
TRADE_LOG_COLUMNS: Final[tuple[str, ...]] = (
    TRADE_LOG_COLUMN_TRADE_DATE,
    TRADE_LOG_COLUMN_SYMBOL,
    TRADE_LOG_COLUMN_SIDE,
    TRADE_LOG_COLUMN_SHARES,
    TRADE_LOG_COLUMN_PRICE,
    TRADE_LOG_COLUMN_COST_TOTAL,
    TRADE_LOG_COLUMN_CASH_AFTER,
    TRADE_LOG_COLUMN_POSITION_AFTER,
)
BENCHMARK_POLICY_LABEL_BUY_AND_HOLD: Final = "Buy and hold the benchmark index"

# How the Compare screen lays several runs on one axis. Session
# ordinals rather than dates by default, because the runs cover different
# ranges and two of them may be on different tickers: absolute dates would
# draw them side by side instead of on top of each other.
COMPARISON_QUERY_ALIGN: Final = "align"
COMPARISON_QUERY_NORMALIZE: Final = "normalize"
COMPARISON_ALIGN_DATE: Final = "date"
COMPARISON_ALIGN_SESSION_ORDINAL: Final = "session_ordinal"
COMPARISON_ALIGNMENTS: Final[tuple[str, ...]] = (
    COMPARISON_ALIGN_DATE,
    COMPARISON_ALIGN_SESSION_ORDINAL,
)
DEFAULT_COMPARISON_ALIGN: Final = COMPARISON_ALIGN_SESSION_ORDINAL

# Every curve starts at 100 on its own first session, which is what makes two
# runs of different capital comparable at a glance.
COMPARISON_NORMALIZE_NONE: Final = "none"
COMPARISON_NORMALIZE_INDEX_100: Final = "index_100"
COMPARISON_NORMALIZATIONS: Final[tuple[str, ...]] = (
    COMPARISON_NORMALIZE_NONE,
    COMPARISON_NORMALIZE_INDEX_100,
)
DEFAULT_COMPARISON_NORMALIZE: Final = COMPARISON_NORMALIZE_INDEX_100
# The first session of the ordinal axis, which is a session count and so
# starts at one rather than at zero.
FIRST_ORDINAL: Final = 1
INDEX_BASE: Final = 100.0
