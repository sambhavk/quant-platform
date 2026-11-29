"""Metric catalog constants (S-11.4 companion of app/constants/simulation.py).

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

# The window GET /api/metrics/summary counts recent job failures over
# (S-15.2's failed_jobs_last_24h).
FAILED_JOB_WINDOW_HOURS: Final = 24
