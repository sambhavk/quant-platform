"""Metric catalog constants, the companion of app/constants/simulation.py.

The six promoted metric keys live in app/constants/simulation.py beside
PROMOTED_METRIC_KEYS, because a promoted key is also a backtest_runs column.
Only the keys and labels that are new with the metric catalog are here.
"""

from __future__ import annotations

from typing import Final

METRIC_KEY_TRADE_COUNT: Final = "trade_count"

METRIC_LABEL_CUMULATIVE_RETURN: Final = "Cumulative return"
METRIC_LABEL_AVERAGE_DAILY_RETURN: Final = "Average daily return"
METRIC_LABEL_STD_DAILY_RETURN: Final = "Daily return standard deviation"
METRIC_LABEL_SHARPE_RATIO: Final = "Sharpe ratio"
METRIC_LABEL_MAXIMUM_DRAWDOWN: Final = "Maximum drawdown"
METRIC_LABEL_FINAL_VALUE: Final = "Final portfolio value"
METRIC_LABEL_TRADE_COUNT: Final = "Trade count"

# A standard deviation of exactly zero means every bar returned the same
# amount, so the Sharpe ratio is reported as this instead of dividing by zero.
ZERO_VOLATILITY_SHARPE_RATIO: Final = 0.0

# The window GET /api/metrics/summary counts recent job failures over for its
# failed_jobs_last_24h figure.
FAILED_JOB_WINDOW_HOURS: Final = 24

METRIC_KEY_EXPOSURE: Final = "exposure"
METRIC_KEY_TURNOVER: Final = "turnover"
METRIC_KEY_HIT_RATE: Final = "hit_rate"

METRIC_LABEL_EXPOSURE: Final = "Time in market"
METRIC_LABEL_TURNOVER: Final = "Turnover"
METRIC_LABEL_HIT_RATE: Final = "Hit rate"

# How a value is to be read, so the comparison table formats a metric it has
# never seen: a fraction of one rendered as a percentage, a bare ratio, money
# in the run's currency, a count, or a multiple of equity.
METRIC_UNIT_PERCENT: Final = "percent"
METRIC_UNIT_RATIO: Final = "ratio"
METRIC_UNIT_CURRENCY: Final = "currency"
METRIC_UNIT_COUNT: Final = "count"
METRIC_UNIT_MULTIPLE: Final = "multiple"

# Every description states the definition the number was computed under, since
# the same metric name means different things on different platforms and a user
# reading the comparison table has only this line to go on.
METRIC_DESCRIPTION_CUMULATIVE_RETURN: Final = (
    "Total growth of the portfolio over the measured window, as a fraction of its starting value."
)
METRIC_DESCRIPTION_AVERAGE_DAILY_RETURN: Final = (
    "Mean of the daily portfolio returns over the measured window. The first session "
    "has no prior close and is not counted."
)
METRIC_DESCRIPTION_STD_DAILY_RETURN: Final = (
    "Standard deviation of the daily portfolio returns over the measured window."
)
METRIC_DESCRIPTION_SHARPE_RATIO: Final = (
    "Mean daily return in excess of the risk-free rate divided by its standard "
    "deviation, annualised by the exchange's own session count."
)
METRIC_DESCRIPTION_MAXIMUM_DRAWDOWN: Final = (
    "Deepest peak-to-trough decline of the portfolio, as a negative fraction of the "
    "peak it fell from."
)
METRIC_DESCRIPTION_FINAL_VALUE: Final = (
    "Marked value of the portfolio on the last session of the measured window."
)
METRIC_DESCRIPTION_TRADE_COUNT: Final = (
    "Number of fills the run placed. Each leg counts once, so a position opened and "
    "closed again counts as two."
)
METRIC_DESCRIPTION_EXPOSURE: Final = (
    "Share of the run's trading sessions on which any symbol was held away from flat. "
    "The session a fill lands on counts as held. Absent for the benchmark, which holds "
    "throughout by construction."
)
METRIC_DESCRIPTION_TURNOVER: Final = (
    "Absolute notional filled over the run divided by the run's mean marked equity. "
    "Not annualised: it measures the window as it stands, so windows of different "
    "lengths are not comparable. Both legs count, so a position opened and closed once "
    "at full equity reads as 2x."
)
METRIC_DESCRIPTION_HIT_RATE: Final = (
    "Share of closed round trips whose net profit is above zero, after the entry and "
    "exit charges allocated to the matched shares. Entries still open on the last "
    "session are not counted, and the metric is absent when the run closed none."
)
